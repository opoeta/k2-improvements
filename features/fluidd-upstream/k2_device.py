"""K2 native device cards, exposed through Moonraker's authenticated API.

Adaptado de Rcpilot33/k2-improvements (features/fluidd/k2_device.py, GPL-3.0)
para a K2 Plus deste repo (fw 1.1.8.0, extrusor DXC2, 2 CFS):

- Le o estado pela porta 9999 (so `get`, nunca `set`).
- Carregar = macro `T0`..`T7` (T0=T1A..T3=T1D, T4=T2A..T7=T2D), com `G28` antes
  se nao homed. NUNCA `BOX_LOAD_MATERIAL` (derruba o Klipper, key60) nem o
  `feedInOrOut` nativo (nao validado com DXC2).
- Descarregar = o mesmo da Central: zera `attempts` e roda `DXC2_END_UNLOAD`.
- Carretel externo, leitura de RFID, edicao e limpeza de slot: DESLIGADOS aqui
  (a Central faz RFID/edicao pelo caminho validado). O card cai no modo
  "bridge antiga" do Fluidd: so detalhes + Load/Unload.
- Guardas: Klipper pronto, impressora parada (standby/complete/cancelled),
  estado nativo ocioso e fresco, slot ocupado, macro existente, um comando por vez.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import math
import re
import time

from tornado.websocket import websocket_connect
from ..common import RequestType

FANS = {"model": ("modelFanPct", 0), "case": ("caseFanPct", 1),
        "side": ("auxiliaryFanPct", 2)}
RGB = re.compile(r"#[0-9A-Fa-f]{6}")
# fw 1.1.8.0: um `get` com as 8 chaves juntas nao devolve o boxsInfo (3 de 3
# tentativas em 12/12/2026); com estas 5 devolve. Ventoinhas vao num get separado.
QUERIES = ({"boxsInfo": 1, "boxConfig": 1, "state": 1, "feedState": 1, "materialDetector1": 1},
           {"modelFanPct": 1, "caseFanPct": 1, "auxiliaryFanPct": 1})
KEYS = tuple(k for q in QUERIES for k in q)
IDLE_PRINT = ("standby", "complete", "cancelled")
UNLOAD = "SET_GCODE_VARIABLE MACRO=DXC2_END_UNLOAD VARIABLE=attempts VALUE=0\nDXC2_END_UNLOAD"


def percentage(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(value) if math.isfinite(value) and 0 <= value <= 100 else None


def number(value):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def tool_index(box_id, slot_id):
    """CFS 1..2 / slot 0..3 -> indice do macro T<n> (T0=T1A ... T7=T2D) ou None."""
    if type(box_id) is not int or type(slot_id) is not int:
        return None
    if not (1 <= box_id <= 2 and 0 <= slot_id <= 3):
        return None
    return (box_id - 1) * 4 + slot_id


def build_script(action, box_id, slot_id, objects):
    """G-code de carregar/descarregar a partir do estado do Klipper, ou erro (str).

    `objects` = resposta do printer.objects.query (print_stats, toolhead e os
    gcode_macro pedidos; objeto inexistente simplesmente nao vem)."""
    state = (objects.get("print_stats") or {}).get("state")
    if state not in IDLE_PRINT:
        return None, "Impressora imprimindo, pausada ou sem leitura do estado"
    if action == "feed":
        n = tool_index(box_id, slot_id)
        if n is None:
            return None, "Slot sem macro T<n> (so CFS 1 e 2)"
        macro = f"T{n}"
    elif action == "retract":
        macro = UNLOAD
    else:
        return None, "Acao desligada aqui: use a Central (calibra.html)"
    name = macro.split()[-1]
    if f"gcode_macro {name}" not in objects:
        return None, f"Macro {name} nao existe (DXC2 inativo?)"
    homed = str((objects.get("toolhead") or {}).get("homed_axes") or "")
    # So o carregar faz home (como a Central); o DXC2_END_UNLOAD ja faz o proprio G28 X Y.
    needs_home = action == "feed" and not all(axis in homed for axis in "xyz")
    return ("G28\n" if needs_home else "") + macro, None


def slots_from_info(info):
    """Treat each boxsInfo response as a snapshot; never retain removed slots.

    Carretel externo (type 1) fica de fora: desligado nesta impressora."""
    slots = []
    boxes = info.get("materialBoxs", []) if isinstance(info, dict) else []
    if not isinstance(boxes, list):
        return slots
    seen = set()
    for box in boxes:
        if not isinstance(box, dict):
            continue
        box_id, box_type = box.get("id"), box.get("type")
        if type(box_id) is not int or type(box_type) is not int:
            continue
        if not (box_type == 0 and 1 <= box_id <= 4 and box.get("state")):
            continue
        materials = box.get("materials", [])
        if not isinstance(materials, list):
            continue
        for material in materials:
            if not isinstance(material, dict):
                continue
            slot_id = material.get("id")
            if type(slot_id) is not int or not 0 <= slot_id < 4:
                continue
            key = (box_id, slot_id)
            if key in seen:
                continue
            seen.add(key)
            color = str(material.get("color", "")).lstrip("#")
            if len(color) == 7 and color.startswith('0'):
                color = color[1:]
            if len(color) == 8:
                color = color[2:]
            color = "#" + color if RGB.fullmatch("#" + color) else None
            material_type = material.get("type") or ""
            state = material.get("state")
            if type(state) is not int:
                state = None
            occupied = state in (1, 2) and bool(material_type)
            # Sem source/revision/can_clear: o Fluidd esconde RFID e edicao.
            slots.append({
                "box_id": box_id, "slot_id": slot_id, "external": False,
                "label": f"{box_id}{chr(65 + slot_id)}",
                "material": str(material_type)[:80],
                "name": str(material.get("name", ""))[:120],
                "brand": str(material.get("vendor") or "")[:120],
                "min_temp": number(material.get("minTemp")),
                "max_temp": number(material.get("maxTemp")),
                "pressure": number(material.get("pressure")),
                "color": color or "#777777", "has_color": color is not None, "occupied": occupied,
                "percent": percentage(material.get("percent")) if occupied else None,
                "humidity": percentage(box.get("humidity")),
            })
    return slots


class K2Device:
    def __init__(self, config):
        self.server = config.get_server()
        self.ws = None
        self.task = None
        self.job = None
        self.closing = False
        self.raw = {}
        self.seen = {}
        self.last_message = 0.
        self.command_lock = asyncio.Lock()
        self.server.register_endpoint("/server/k2_device/status", RequestType.GET,
                                      self._status_request)
        self.server.register_endpoint("/server/k2_device/fan", RequestType.POST,
                                      self._fan_request)
        self.server.register_endpoint("/server/k2_device/filament", RequestType.POST,
                                      self._filament_request)
        self.server.register_notification("k2_device:status_changed", "k2_device_status_changed")

    async def component_init(self):
        self.task = asyncio.create_task(self._connect())

    def _fresh(self, key):
        # Native status is a full snapshot on connect followed by deltas.
        # Unchanged fan speeds and idle flags remain valid while messages
        # arrive on this connection. CFS snapshots still expire independently.
        updated = self.seen.get(key) if key in ('boxsInfo', 'boxConfig') else self.last_message
        return (self.ws is not None and key in self.seen and updated is not None
                and time.monotonic() - updated < 10.)

    def _busy(self):
        return self.job is not None and not self.job.done()

    def status(self):
        fresh = self._fresh("state") and self._fresh("feedState")
        idle = fresh and self.raw.get("state") in (0, 2, 3, 4)
        idle = idle and self.raw.get("feedState") in (0, 3, 14)
        pending = self._busy()
        can_feed = bool(idle and not pending and self._fresh("boxsInfo"))
        return {
            "connected": self.ws is not None,
            "fans": {name: percentage(self.raw.get(key)) if self._fresh(key) else None
                     for name, (key, _) in FANS.items()},
            "slots": slots_from_info(self.raw.get("boxsInfo")) if self._fresh("boxsInfo") else [],
            "can_feed": can_feed,
            "can_scan": False,
            "pending": pending,
            "feed_state": self.raw.get("feedState") if fresh else None,
            "auto_refill": self.raw.get("boxConfig", {}).get("autoRefill") == 1
                           if self._fresh("boxConfig") else None,
        }

    def _notify(self):
        self.server.send_event("k2_device:status_changed", self.status())

    async def _status_request(self, request):
        return self.status()

    def _require_ready(self):
        connection = self.server.lookup_component("klippy_connection")
        if not connection.is_ready():
            raise self.server.error("Klipper is not ready", 409)
        if self.ws is None or not self._fresh("state"):
            raise self.server.error("Creality device service is disconnected or stale", 503)

    async def _fan_request(self, request):
        async with self.command_lock:
            self._require_ready()
            name = request.get_str("fan")
            speed = request.get_int("speed")
            if name not in FANS or not 0 <= speed <= 100:
                raise self.server.error("Invalid fan or speed", 400)
            key, index = FANS[name]
            if not self._fresh(key):
                raise self.server.error("Fan status is unavailable", 409)
            # Same P mapping and rounding as Creality Print. Use Moonraker for
            # G-code so existing Klipper errors/permissions remain in effect.
            api = self.server.lookup_component("klippy_apis")
            await api.run_gcode(f"M106 P{index} S{int(speed * 255 / 100 + .5)}")
            return {"sent": True}

    async def _filament_request(self, request):
        async with self.command_lock:
            self._require_ready()
            box_id = request.get_int("box_id")
            slot_id = request.get_int("slot_id")
            action = request.get_str("action")
            if action not in ("feed", "retract"):
                raise self.server.error("Acao desligada aqui: use a Central (calibra.html)", 409)
            state = self.status()
            if not state["can_feed"]:
                raise self.server.error("Printer is busy or filament status is unavailable", 409)
            slot = next((s for s in state["slots"]
                         if s["box_id"] == box_id and s["slot_id"] == slot_id), None)
            if slot is None or not slot["occupied"]:
                raise self.server.error("Select an occupied slot with a known material", 400)
            # Klipper alem do estado nativo: nunca confiar num "ocioso" velho.
            n = tool_index(box_id, slot_id)
            objects = {"print_stats": ["state"], "toolhead": ["homed_axes"],
                       "gcode_macro DXC2_END_UNLOAD": None}
            if n is not None:
                objects[f"gcode_macro T{n}"] = None
            api = self.server.lookup_component("klippy_apis")
            result = await api.query_objects(objects, default={})
            script, error = build_script(action, box_id, slot_id, result)
            if error:
                raise self.server.error(error, 409)
            # The awaited Klipper query may have allowed a disconnect or update.
            self._require_ready()
            if not self.status()["can_feed"]:
                raise self.server.error("Device state changed; refresh and retry", 409)
            # T<n> leva minutos (aquece, corta, purga): roda em segundo plano e
            # o card fica "pending" ate acabar. Nunca repete sozinho.
            self.job = asyncio.create_task(self._run(api, script))
            self._notify()
            return {"sent": True}

    async def _run(self, api, script):
        try:
            await api.run_gcode(script)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logging.info("k2_device: %r falhou: %s", script, exc)
            self.server.send_event("server:gcode_response", f"!! K2 CFS: {exc}")
        finally:
            self._notify()

    async def _poll(self):
        while self.ws is not None:
            for query in QUERIES:
                await self.ws.write_message(json.dumps({"method": "get", "params": query}))
            self._notify()  # Also expires stale fields if only some keys arrive.
            await asyncio.sleep(3.)

    async def _connect(self):
        while not self.closing:
            poll = None
            try:
                # Fixed loopback destination: follows the selected Moonraker
                # printer and works with HTTPS and remote Fluidd connections.
                self.ws = await websocket_connect("ws://127.0.0.1:9999", connect_timeout=5.,
                                                  max_message_size=1024 * 1024)
                self.raw, self.seen = {}, {}
                self.last_message = 0.
                poll = asyncio.create_task(self._poll())
                while True:
                    message = await asyncio.wait_for(self.ws.read_message(), 12.)
                    if message is None:
                        break
                    # A 9999 espera "ok" no heart_beat (igual a Central).
                    if "heart_beat" in message:
                        await self.ws.write_message("ok")
                        continue
                    try:
                        data = json.loads(message)
                        if not isinstance(data, dict):
                            continue
                        data = data.get("params", data)
                        if not isinstance(data, dict):
                            continue
                        self.last_message = time.monotonic()
                        for key in KEYS:
                            if key in data and (key != "boxConfig" or isinstance(data[key], dict)):
                                self.raw[key] = data[key]
                                self.seen[key] = time.monotonic()
                        self._notify()
                    except (ValueError, TypeError):
                        continue
            except asyncio.CancelledError:
                raise
            except Exception:
                # Service may be absent during boot. Reconnect without flooding logs.
                pass
            finally:
                if poll is not None:
                    poll.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await poll
                if self.ws is not None:
                    self.ws.close()
                self.ws = None
                self.raw, self.seen = {}, {}
                self.last_message = 0.
                self._notify()
            if not self.closing:
                await asyncio.sleep(5.)

    async def close(self):
        self.closing = True
        for task in (self.task, self.job):
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task


def load_component(config):
    return K2Device(config)
