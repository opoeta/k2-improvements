#!/usr/bin/env python3
"""python3 test_k2_device.py - k2_device sem Moonraker nem impressora:
carregar = T0..T7 (G28 antes se nao homed), descarregar = DXC2_END_UNLOAD com
attempts zerado, guardas de impressao/macro/slot, carretel externo e acoes
RFID/edicao desligadas, um comando por vez."""
import asyncio
import importlib
import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
# o componente importa "..common" e tornado: pacotes falsos em volta desta pasta
for nome, caminho in (("mk", None), ("mk.comp", HERE)):
    mod = types.ModuleType(nome)
    mod.__path__ = [caminho] if caminho else []
    sys.modules[nome] = mod
common = types.ModuleType("mk.common")
common.RequestType = types.SimpleNamespace(GET=1, POST=2)
sys.modules["mk.common"] = common
if "tornado" not in sys.modules:
    try:
        import tornado.websocket  # noqa: F401
    except ImportError:
        tws = types.ModuleType("tornado.websocket")
        tws.websocket_connect = None
        sys.modules["tornado"] = types.ModuleType("tornado")
        sys.modules["tornado.websocket"] = tws
k2 = importlib.import_module("mk.comp.k2_device")

UNLOAD = "SET_GCODE_VARIABLE MACRO=DXC2_END_UNLOAD VARIABLE=attempts VALUE=0\nDXC2_END_UNLOAD"
MACROS = {f"gcode_macro T{n}": {} for n in range(8)}
MACROS["gcode_macro DXC2_END_UNLOAD"] = {}


def klipper(state="standby", homed="xyz", macros=MACROS):
    return dict(macros, print_stats={"state": state}, toolhead={"homed_axes": homed})


# ---- mapeamento slot -> T<n> ----
assert [k2.tool_index(b, s) for b in (1, 2) for s in range(4)] == list(range(8))
for ruim in ((0, 0), (3, 0), (4, 3), (1, 4), (1, -1), (True, 0), ("1", 0), (1, None)):
    assert k2.tool_index(*ruim) is None, ruim

# ---- script de carregar/descarregar ----
assert k2.build_script("feed", 2, 1, klipper()) == ("T5", None)
assert k2.build_script("feed", 1, 0, klipper(homed="xy")) == ("G28\nT0", None)
assert k2.build_script("feed", 1, 0, klipper(homed="")) == ("G28\nT0", None)
assert k2.build_script("retract", 2, 3, klipper()) == (UNLOAD, None)
assert k2.build_script("retract", 1, 0, klipper(homed="z")) == (UNLOAD, None)     # o macro faz o home
for estado in ("complete", "cancelled"):
    assert k2.build_script("feed", 1, 2, klipper(estado)) == ("T2", None)
for estado in ("printing", "paused", "error", "startup", None):
    for acao in ("feed", "retract"):
        script, erro = k2.build_script(acao, 1, 0, klipper(estado))
        assert script is None and "imprimindo" in erro, (estado, acao)
assert k2.build_script("feed", 1, 0, {})[0] is None            # Klipper sem resposta
script, erro = k2.build_script("feed", 3, 0, klipper())
assert script is None and "CFS 1 e 2" in erro
sem_t6 = dict(MACROS)
del sem_t6["gcode_macro T6"]
script, erro = k2.build_script("feed", 2, 2, klipper(macros=sem_t6))
assert script is None and "T6" in erro
script, erro = k2.build_script("retract", 1, 0, klipper(macros={}))
assert script is None and "DXC2_END_UNLOAD" in erro
for acao in ("scan", "edit", "clear", "feedInOrOut", ""):
    script, erro = k2.build_script(acao, 1, 0, klipper())
    assert script is None and "Central" in erro, acao

# ---- slots: amostra real da 9999 (fw 1.1.8.0, 12/12/2026) resumida ----
INFO = {"materialBoxs": [
    {"id": 0, "state": 0, "type": 1, "materials": [
        {"id": 0, "type": "PLA", "color": "#0ffffff", "state": 1}]},
    {"id": 1, "state": 1, "type": 0, "humidity": 61.0, "materials": [
        {"id": 0, "vendor": "Generic", "type": "PLA", "name": "Generic PLA-Silk", "rfid": "00002",
         "color": "#0ff0080", "minTemp": 190, "maxTemp": 230, "pressure": 0.02, "percent": 100,
         "state": 1, "selected": 0},
        {"id": 1, "type": "", "color": "", "percent": 100, "state": 0}]},
    {"id": 2, "state": 1, "type": 0, "humidity": 60.0, "materials": [
        {"id": 0, "vendor": "Creality", "type": "PLA", "name": "Hyper PLA", "rfid": "01001",
         "color": "#0ffffff", "minTemp": 190, "maxTemp": 240, "pressure": 0.044, "percent": 51,
         "state": 2, "selected": 0},
        {"id": 1, "type": "", "color": "", "percent": 100, "state": 1}]},
]}
slots = k2.slots_from_info(INFO)
assert [s["label"] for s in slots] == ["1A", "1B", "2A", "2B"]       # sem carretel externo
assert not any(s["external"] for s in slots)
assert [s["occupied"] for s in slots] == [True, False, True, False]
assert slots[0]["color"] == "#ff0080" and slots[2]["percent"] == 51
for s in slots:   # sem source/revision/can_clear o Fluidd nao oferece RFID nem edicao
    assert not {"source", "revision", "can_clear"} & set(s), s


# ---- pedido ponta a ponta com Moonraker falso ----
class Recusou(Exception):
    pass


class Req(dict):
    def get_str(self, k, d=None):
        return str(self.get(k, d))

    def get_int(self, k, d=None):
        return int(self.get(k, d))


class Apis:
    def __init__(self):
        self.estado, self.homed, self.scripts = "standby", "xyz", []
        self.solta = None

    async def query_objects(self, objs, default=None):
        return {k: v for k, v in klipper(self.estado, self.homed).items() if k in objs}

    async def run_gcode(self, script):
        self.scripts.append(script)
        await self.solta.wait()      # T<n> leva minutos: segura ate o teste soltar


class Server:
    def __init__(self):
        self.apis, self.eventos = Apis(), []
        self.pronto = types.SimpleNamespace(is_ready=lambda: True)

    error = staticmethod(lambda msg, code=400: Recusou(msg))

    def register_endpoint(self, *a):
        pass

    def register_notification(self, *a):
        pass

    def send_event(self, *a):
        self.eventos.append(a)

    def lookup_component(self, nome):
        return self.apis if nome == "klippy_apis" else self.pronto


async def ponta_a_ponta():
    srv = Server()
    srv.apis.solta = asyncio.Event()
    dev = k2.K2Device(types.SimpleNamespace(get_server=lambda: srv))
    dev.ws = object()
    agora = time.monotonic()
    dev.raw = {"boxsInfo": INFO, "state": 2, "feedState": 0}
    dev.seen = {k: agora for k in dev.raw}
    dev.last_message = agora
    assert dev.status()["can_feed"] and dev.status()["can_scan"] is False

    async def pede(**p):
        try:
            return await dev._filament_request(Req(p))
        except Recusou as e:
            return str(e)

    assert "Central" in await pede(box_id=1, slot_id=0, action="scan")
    assert "Central" in await pede(box_id=1, slot_id=0, action="edit")
    assert "occupied" in await pede(box_id=1, slot_id=1, action="feed")      # slot vazio
    assert "occupied" in await pede(box_id=0, slot_id=0, action="feed")   # externo nao existe
    for estado in ("printing", "paused"):
        srv.apis.estado = estado
        assert "imprimindo" in await pede(box_id=2, slot_id=0, action="feed")
    srv.apis.estado = "standby"
    dev.raw["feedState"] = 5                                               # CFS ocupado
    assert "busy" in await pede(box_id=2, slot_id=0, action="feed")
    dev.raw["feedState"] = 0
    assert srv.apis.scripts == [] and dev.job is None

    srv.apis.homed = "xy"
    assert await pede(box_id=2, slot_id=0, action="feed") == {"sent": True}
    await asyncio.sleep(0)
    assert srv.apis.scripts == ["G28\nT4"]
    assert dev.status()["pending"] and not dev.status()["can_feed"]
    assert "busy" in await pede(box_id=1, slot_id=0, action="retract")     # um por vez
    srv.apis.solta.set()
    await dev.job
    assert not dev.status()["pending"]

    srv.apis.homed = "xyz"
    srv.apis.solta = asyncio.Event()
    srv.apis.solta.set()
    assert await pede(box_id=1, slot_id=0, action="retract") == {"sent": True}
    await dev.job
    assert srv.apis.scripts[-1] == UNLOAD
    assert not any("BOX_LOAD_MATERIAL" in s or "feedInOrOut" in s for s in srv.apis.scripts)

    # falha do macro vira linha de erro no console, sem repetir sozinho
    async def falha(script):
        srv.apis.scripts.append(script)
        raise RuntimeError("Must home axis first")
    srv.apis.run_gcode = falha
    assert await pede(box_id=1, slot_id=0, action="feed") == {"sent": True}
    await dev.job
    assert srv.apis.scripts[-1] == "T0" and srv.apis.scripts.count("T0") == 1
    assert ("server:gcode_response", "!! K2 CFS: Must home axis first") in srv.eventos


asyncio.run(ponta_a_ponta())
print("OK")
