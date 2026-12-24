#!/usr/bin/env python3
"""python3 test_guardas.py - guardas dos componentes, sem Moonraker nem impressora:
recurso nao troca durante print, chave do DXC2 fora da faixa, URL do Spoolman com
quebra de linha, material do slot do CFS fora do padrao."""
import asyncio
import importlib
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
# os componentes importam "..common": pacote falso em volta desta pasta
for nome, caminho in (("mk", None), ("mk.comp", HERE)):
    mod = types.ModuleType(nome)
    mod.__path__ = [caminho] if caminho else []
    sys.modules[nome] = mod
common = types.ModuleType("mk.common")
common.RequestType = types.SimpleNamespace(GET=1, POST=2)
sys.modules["mk.common"] = common
feats = importlib.import_module("mk.comp.k2_features")
dxc = importlib.import_module("mk.comp.k2_dxc2")
spool = importlib.import_module("mk.comp.spoolman_admin")
cfs = importlib.import_module("mk.comp.k2_cfs_edit")


class Recusou(Exception):
    pass


class Req(dict):
    def get_request_type(self):
        return 2

    def get_str(self, k, d=None):
        return self.get(k, d)

    def get_int(self, k, d=None):
        return int(self.get(k, d))


class Kapis:
    estado = "printing"

    async def query_objects(self, objs, default=None):
        return {"print_stats": {"state": self.estado}} if self.estado else default


class Server:
    error = staticmethod(lambda msg, code=400: Recusou(msg))
    kapis = Kapis()

    def lookup_component(self, nome):
        return self.kapis

    def restart(self, delay=0):
        pass


def recusa(fn):
    try:
        fn()
    except Recusou as e:
        return str(e)
    raise AssertionError("deveria recusar")


# recurso: recusa imprimindo ou pausado, sem tocar em nada
f = feats.K2Features.__new__(feats.K2Features)
f.server = Server()
chamadas = []
f._enable = f._disable = lambda feat: chamadas.append("troca")
f._restart_klipper = lambda: chamadas.append("restart")
pedido = Req(feature="axis_twist", action="enable")
for estado in ("printing", "paused"):
    f.server.kapis.estado = estado
    assert "andamento" in recusa(lambda: asyncio.run(f._handle(pedido)))
assert chamadas == []
for estado in ("standby", None):          # None = klippy fora do ar: segue
    f.server.kapis.estado = estado
    asyncio.run(f._handle(pedido))
assert chamadas == ["troca", "restart"] * 2

# DXC2: fora da faixa e recusado antes de abrir o box.cfg
d = dxc.K2Dxc2.__new__(dxc.K2Dxc2)
d.server = Server()
for chave, valor in (("check_cut_pos_x_min", "-95"), ("Tn_extrude_temp", "999"), ("Tn_retrude", "18")):
    assert "faixa" in recusa(lambda: d._set(Req(key=chave, value=valor)))
assert set(dxc.FAIXAS) == set(dxc.WHITELIST)
# DXC2 ja ativo: "ativar" nao toca no box.cfg (BOX_CFG nem existe no PC)
ativo_real, dxc._ativo = dxc._ativo, lambda: True
assert d._enable()["aviso"] == "ja ativo"
dxc._ativo = ativo_real

# Spoolman: URL com quebra de linha nao chega no moonraker.conf; gravacao mantem o resto
pasta = tempfile.mkdtemp()
conf = os.path.join(pasta, "moonraker.conf")
open(conf, "w").write("[server]\nport: 7125\n")
s = spool.SpoolmanAdmin.__new__(spool.SpoolmanAdmin)
s.server, s.conf_path = Server(), conf
for ruim in ("10.0.0.2:7912\n[update_manager x]\ntype: web", "10.0.0.2:7912/a b", "10.0.0.2#x"):
    assert "invalida" in recusa(lambda: asyncio.run(s._handle_config(Req(server=ruim))))
assert open(conf).read() == "[server]\nport: 7125\n"
asyncio.run(s._handle_config(Req(server="10.0.0.2:7912")))
assert "port: 7125" in open(conf).read() and "server: http://10.0.0.2:7912" in open(conf).read()
assert open(conf + ".bak-admin").read() == "[server]\nport: 7125\n" and not os.path.exists(conf + ".tmp")
# CFS: material estranho e recusado antes de abrir os JSONs do firmware; os que o cliente
# e a pagina antiga mandam passam da validacao (no PC param na falta dos arquivos do box)
c = cfs.K2CfsEdit.__new__(cfs.K2CfsEdit)
c.server = Server()
edita = lambda mat: recusa(lambda: asyncio.run(c._edita(Req(tnn="T1A", materialType=mat, color="#112233"))))
for ruim in ("", "PLA;M112", "PLA\nG28", "-PLA", "X" * 21):
    assert "materialType" in edita(ruim), ruim
for bom in ("pla", "PETG-CF", "Hyper PLA", "PLA+", "PA6-CF", " abs "):
    assert "arquivos do box" in edita(bom), bom
temps = lambda a, b: recusa(lambda: asyncio.run(c._edita(
    Req(tnn="T1A", materialType="PLA", color="#112233", minTemp=a, maxTemp=b))))
for a, b in ((0, 240), (-5, 240), (250, 240), (190, 999)):
    assert "temperatura" in temps(a, b), (a, b)
assert "arquivos do box" in temps(190, 240) and "arquivos do box" in temps(350, 350)
print("OK")
