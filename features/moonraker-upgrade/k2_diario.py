# K2 diario de falhas: a cada pausa, erro ou queda do Klipper durante a impressao grava
# o que so existe naquele instante (codigo, slot, temperaturas, Z-offset) no banco do
# Moonraker (namespace k2_diario), e conta trocas por slot do CFS. A Central le pelo
# GET /server/database/item?namespace=k2_diario. So observa: nao manda gcode.
from __future__ import annotations
import asyncio
import logging
import re
import time
from collections import deque
from typing import TYPE_CHECKING, Any, Deque, Dict, Optional, Tuple

if TYPE_CHECKING:
    from ..confighelper import ConfigHelper

NS = "k2_diario"
MAX_ENTRADAS = 100
INTERVALO = 10.0  # uma troca de filamento leva bem mais que isso
COD = re.compile(r"key\d+")  # key60/key22 tem 2 digitos
OBJETOS = {
    "print_stats": None,
    "extruder": ["temperature", "target"],
    "heater_bed": ["temperature", "target"],
    "gcode_move": ["homing_origin"],
    "box": None,
    "filament_switch_sensor filament_sensor": ["filament_detected"],
}


def slot_ativo(box: Dict[str, Any]) -> Optional[str]:
    for n in range(1, 5):
        letra = str((box.get("T%d" % n) or {}).get("filament"))
        if letra in ("A", "B", "C", "D"):
            return "T%d%s" % (n, letra)
    return None


def monta_entrada(tipo: str, st: Dict[str, Any], linhas, agora: float) -> Dict[str, Any]:
    ps = st.get("print_stats") or {}
    box = st.get("box") or {}
    slot = slot_ativo(box)
    msg = str(ps.get("message") or "")
    erros = [m for t, m in linhas if agora - t < 120]
    codigo = None
    for texto in [msg] + erros[::-1]:
        achou = COD.search(texto)
        if achou:
            codigo = achou.group(0)
            break
    bico = st.get("extruder") or {}
    origem = (st.get("gcode_move") or {}).get("homing_origin") or []
    sensor = st.get("filament_switch_sensor filament_sensor") or {}
    umidade = (box.get(slot[:2]) or {}).get("dry_and_humidity") if slot else None
    return {
        "t": int(agora),
        "tipo": tipo,
        "arquivo": ps.get("filename") or "",
        "codigo": codigo,
        "msg": msg[:300],
        "slot": slot,
        "camada": (ps.get("info") or {}).get("current_layer"),
        "filamento_mm": round(float(ps.get("filament_used") or 0)),
        "bico": bico.get("temperature"),
        "bico_alvo": bico.get("target"),
        "mesa": (st.get("heater_bed") or {}).get("temperature"),
        "z_offset": origem[2] if len(origem) > 2 else None,
        "sensor": sensor.get("filament_detected"),
        "umidade": umidade,
        "linhas": erros[-8:],
    }


class K2Diario:
    def __init__(self, config: ConfigHelper) -> None:
        self.server = config.get_server()
        self.server.load_component(config, "job_state")
        self.db = self.server.load_component(config, "database")
        self.linhas: Deque[Tuple[float, str]] = deque(maxlen=20)
        self.ultimo: Dict[str, Any] = {}
        self.slot: Optional[str] = None
        self.imprimindo = False
        self.trava = asyncio.Lock()
        self.timer = self.server.get_event_loop().register_timer(self._tick)
        reg = self.server.register_event_handler
        reg("server:gcode_response", self._resposta)
        reg("job_state:started", self._inicio)
        reg("job_state:resumed", self._retomada)
        reg("job_state:paused", self._pausa)
        reg("job_state:error", self._erro)
        reg("job_state:complete", self._fim)
        reg("job_state:cancelled", self._fim)
        reg("job_state:standby", self._fim)
        reg("server:klippy_shutdown", self._queda)
        # Klipper reiniciado no meio do print (sem shutdown): so encerra, senao "imprimindo"
        # ficava preso e um shutdown ocioso depois virava queda falsa
        reg("server:klippy_disconnect", self._fim)

    def _resposta(self, resposta: str) -> None:
        if resposta.startswith("!!") or COD.search(resposta):
            self.linhas.append((time.time(), resposta[:300]))

    async def _le(self) -> Dict[str, Any]:
        kapis = self.server.lookup_component("klippy_apis")
        st = await kapis.query_objects(OBJETOS, default={})
        if st:
            self.ultimo = st
        return st

    async def _banco(self, chave: str, padrao: Any) -> Any:
        return await self.db.get_item(NS, chave, padrao)

    async def _conta(self, slot: str, campo: str) -> None:
        async with self.trava:
            slots = dict(await self._banco("slots", {}))
            dado = dict(slots.get(slot) or {"trocas": 0, "falhas": 0})
            dado[campo] = dado.get(campo, 0) + 1
            slots[slot] = dado
            await self.db.insert_item(NS, "slots", slots)

    async def _grava(self, tipo: str) -> None:
        entrada = monta_entrada(tipo, self.ultimo, list(self.linhas), time.time())
        async with self.trava:
            lista = list(await self._banco("entradas", []))
            lista.append(entrada)
            await self.db.insert_item(NS, "entradas", lista[-MAX_ENTRADAS:])
        # pausa sem codigo = pausa pedida: nao e culpa do slot
        if entrada["slot"] and (entrada["codigo"] or tipo != "pausa"):
            await self._conta(entrada["slot"], "falhas")
        logging.info("k2_diario: %s %s %s", tipo, entrada["codigo"], entrada["slot"])

    async def _tick(self, eventtime: float) -> float:
        try:
            st = await self._le()
            slot = slot_ativo(st.get("box") or {})
            if slot and self.slot and slot != self.slot:
                await self._conta(slot, "trocas")
            self.slot = slot or self.slot
        except Exception:
            logging.exception("k2_diario: leitura falhou")
        return eventtime + INTERVALO

    def _retomada(self, *args: Any) -> None:
        self.imprimindo = True
        self.timer.start()

    def _inicio(self, *args: Any) -> None:
        self.slot = None
        self.ultimo = {}
        self.linhas.clear()
        self._retomada()

    def _fim(self, *args: Any) -> None:
        self.imprimindo = False
        self.timer.stop()

    async def _pausa(self, *args: Any) -> None:
        await self._le()
        await self._grava("pausa")

    async def _erro(self, *args: Any) -> None:
        if not self.imprimindo:
            return
        self._fim()
        await self._le()
        await self._grava("erro")

    async def _queda(self) -> None:
        # o Klipper ja nao responde: vale a ultima leitura feita durante o print
        if not self.imprimindo:
            return
        self._fim()
        await self._grava("queda")

    async def close(self) -> None:
        self.timer.stop()


def load_component(config: ConfigHelper) -> K2Diario:
    return K2Diario(config)
