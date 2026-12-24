#!/usr/bin/env python3
"""python3 test_k2_diario.py - sem Moonraker: grava entradas e conta slots com um banco falso."""
import asyncio

import k2_diario as d


class Banco:
    def __init__(self):
        self.d = {}

    async def get_item(self, ns, k, padrao):
        return self.d.get(k, padrao)

    async def insert_item(self, ns, k, v):
        self.d[k] = v


class Kapis:
    st = {}

    async def query_objects(self, objs, default=None):
        return self.st


class Timer:
    def start(self):
        pass

    def stop(self):
        pass


class Loop:
    def register_timer(self, cb):
        return Timer()


class Servidor:
    def __init__(self):
        self.db, self.k = Banco(), Kapis()

    def get_server(self):
        return self

    def load_component(self, config, nome):
        return self.db

    def lookup_component(self, nome):
        return self.k

    def get_event_loop(self):
        return Loop()

    def register_event_handler(self, ev, cb):
        pass


def estado(slot, msg=""):
    return {"print_stats": {"filename": "a.gcode", "message": msg, "filament_used": 12.4},
            "box": {"T1": {"filament": slot, "dry_and_humidity": "58"}},
            "gcode_move": {"homing_origin": [0, 0, 0.075, 0]}}


async def main():
    s = Servidor()
    c = d.K2Diario(s)
    c._inicio()
    s.k.st = estado("A")
    await c._tick(0)
    s.k.st = estado("B")
    await c._tick(10)
    assert s.db.d["slots"] == {"T1B": {"trocas": 1, "falhas": 0}}, s.db.d
    c._resposta('!! {"code":"key846", "msg":"x"}')
    c._resposta("// conversa qualquer")
    await c._pausa()
    e = s.db.d["entradas"][-1]
    assert (e["codigo"], e["slot"], e["z_offset"], e["umidade"], len(e["linhas"])) == ("key846", "T1B", 0.075, "58", 1), e
    assert s.db.d["slots"]["T1B"]["falhas"] == 1
    c.linhas.clear()
    await c._pausa()  # pausa pedida pelo usuario: registra, mas nao culpa o slot
    assert s.db.d["entradas"][-1]["codigo"] is None and s.db.d["slots"]["T1B"]["falhas"] == 1
    await c._queda()
    assert s.db.d["entradas"][-1]["tipo"] == "queda" and s.db.d["slots"]["T1B"]["falhas"] == 2
    c._inicio()
    c._resposta('!! {"code":"key60", "msg":"Internal error"}')
    await c._queda()  # codigo de 2 digitos tambem entra
    assert s.db.d["entradas"][-1]["codigo"] == "key60"
    n = len(s.db.d["entradas"])
    await c._queda()  # fora de impressao: nada
    await c._erro()
    assert len(s.db.d["entradas"]) == n
    for _ in range(d.MAX_ENTRADAS + 5):
        await c._grava("pausa")
    assert len(s.db.d["entradas"]) == d.MAX_ENTRADAS
    print("OK")


asyncio.run(main())
