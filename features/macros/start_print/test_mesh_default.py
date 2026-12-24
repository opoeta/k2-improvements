#!/usr/bin/env python3
"""python3 test_mesh_default.py - renderiza START_PRINT e o wrapper do KAMP com o jinja2
do Klipper (delimitadores { }). Precisa de jinja2: roda no python da impressora.
Confere: mesh final gravado como "default" (o G28 de fabrica recarrega ele), sem
re-escalar; M221 S100; PROFILE repassado pelo wrapper com o PATCH K2 (5x5) intacto."""
import os
import re

import jinja2

HERE = os.path.dirname(os.path.abspath(__file__))
FEAT = os.path.join(HERE, "..", "..")
ENV = jinja2.Environment("{%", "%}", "{", "}")


class Obj(dict):
    # atributo ausente -> AttributeError -> jinja tenta [] -> KeyError -> undefined
    # (igual ao GetStatusWrapper do Klipper: printer.cartographer sem carto = falso)
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)


def corpo(arquivo, secao):
    cfg = open(os.path.join(FEAT, arquivo), encoding="utf-8").read()
    txt = cfg.split("[%s]\n" % secao)[1].split("gcode:\n", 1)[1]
    txt = re.split(r"^\[", txt, flags=re.M)[0]
    linhas = [l for l in txt.splitlines() if not l.lstrip().startswith("#")]
    return "\n".join(re.sub(r"\s+#.*$", "", l) for l in linhas)   # comentario no fim da linha


START = corpo("macros/start_print/start_print.cfg", "gcode_macro START_PRINT")
KAMP = corpo("kamp-adaptive-purge/Adaptive_Meshing.cfg", "gcode_macro BED_MESH_CALIBRATE")


def linhas(tpl, printer, **params):
    out = ENV.from_string(tpl).render(printer=printer, params=Obj(params),
                                      action_respond_info=lambda m: "",
                                      action_raise_error=lambda m: "")
    return [l.strip() for l in out.splitlines() if l.strip()]


def impressora(sv, carto=False, extra=True, objetos=(), torre=None, mesa=25.0):
    p = Obj({
        "gcode_macro _START_PRINT_VARS": Obj(heat_soak=0, offset_default=0, offset_pla=0,
                                             soak_medio_min=10, soak_grande_min=20, soak_pequeno_min=5),
        "gcode_macro _K2_MALHA": Obj(t=0),
        "gcode_macro _K2_MESA_QUENTE": Obj(ref=0, minutos=0),
        "save_variables": Obj(variables=sv),
        "toolhead": Obj(homed_axes="xyz"),
        # como no Klipper: settings so lista secoes com opcao LIDA ([k2_mesh_scale] nao
        # tem nenhuma, entao nunca aparece la); config lista todas as secoes do cfg
        "configfile": Obj(
            settings=Obj(bed_mesh=Obj(mesh_min=[5.0, 5.0], mesh_max=[345.0, 345.0], probe_count=[5, 5])),
            config=Obj({"k2_mesh_scale": {}} if extra else {})),
        "exclude_object": Obj(objects=[Obj(polygon=list(o)) for o in objetos]),
        "gcode_macro _KAMP_Settings": Obj(verbose_enable=False, probe_dock_enable=False,
                                          attach_macro="", detach_macro="",
                                          mesh_margin=0, fuzz_amount=0),
    })
    p["heater_bed"] = Obj(temperature=mesa)
    if torre:
        p["prime_tower"] = Obj(detected=True, polygon=torre)
    if carto:
        p["cartographer"] = Obj(state="ready")   # status nao vazio = verdadeiro, como no Klipper
    return p


def depois(ls, prefixo):
    return [l for l in ls if l.startswith(prefixo)]


ESC = {"mesh_scale": 0.3}
A = dict(BED_TEMP=60, MATERIAL="PLA", CURR_BED_TYPE="Textured PEI Plate")

# ADAPTIVE=1 + escala: escala E grava default no mesmo passo, uma vez, antes do offset
ls = linhas(START, impressora(ESC), ADAPTIVE=1, **A)
sc = depois(ls, "BED_MESH_SCALE")
assert sc == ['BED_MESH_SCALE FACTOR=0.3 TRIM="" SAVE=default'], sc
assert ls.index(sc[0]) > ls.index("BED_MESH_CALIBRATE ADAPTIVE=1"), "escala depois do mesh"
assert ls.index(sc[0]) < next(i for i, l in enumerate(ls) if l.startswith("SET_GCODE_OFFSET")), "antes do offset"
assert "M221 S100" in ls and ls.index("M221 S100") == ls.index("M220 S100") + 1, "M221 junto do M220"

# ADAPTIVE=1 sem escala: o BED_MESH_CALIBRATE ja salva default -> nada a fazer
assert depois(linhas(START, impressora({}), ADAPTIVE=1, **A), "BED_MESH_SCALE") == []

# ADAPTIVE=0: carrega o perfil por temperatura (cru), escala e grava default
ls = linhas(START, impressora(ESC), ADAPTIVE=0, **A)
assert "BED_MESH_PROFILE LOAD=60.0c_0.0c" in ls
assert ls.index(depois(ls, "BED_MESH_SCALE")[0]) > ls.index("BED_MESH_PROFILE LOAD=60.0c_0.0c")
assert depois(ls, "BED_MESH_SCALE") == ['BED_MESH_SCALE FACTOR=0.3 TRIM="" SAVE=default']
# ADAPTIVE=0 sem escala: o default precisa virar o perfil carregado (G28 recarrega ele)
assert depois(linhas(START, impressora({}), ADAPTIVE=0, **A), "BED_MESH_SCALE") == ["BED_MESH_SCALE SAVE=default"]

# sem a feature mesh_scale: nao manda SAVE= (comando desconhecido abortaria o print)
assert depois(linhas(START, impressora({}, extra=False), ADAPTIVE=0, **A), "BED_MESH_SCALE") == []
assert depois(linhas(START, impressora(ESC, extra=False), ADAPTIVE=1, **A), "BED_MESH_SCALE") == ['BED_MESH_SCALE FACTOR=0.3 TRIM=""']
# Cartographer: fora do escopo, nada muda
assert depois(linhas(START, impressora(ESC, carto=True), ADAPTIVE=1, **A), "BED_MESH_SCALE") == ['BED_MESH_SCALE FACTOR=0.3 TRIM=""']

# ---- wrapper do KAMP ----
OBJ = ([[100, 120], [140, 120], [140, 160], [100, 160]],)
def cal(**params):
    ls = depois(linhas(KAMP, impressora({}, objetos=OBJ), **params), "_BED_MESH_CALIBRATE")
    assert len(ls) == 1, ls
    assert "PROBE_COUNT=5,5" in ls[0], "PATCH K2: contagem travada na do config"
    return ls[0]

sem = cal(ADAPTIVE=1)                     # START_PRINT adaptativo: igual a antes
assert "PROFILE" not in sem and "mesh_min=100.0,120.0" in sem and "mesh_max=140.0,160.0" in sem, sem
p = cal(PROFILE="60.0c_0.0c")             # _CREATE_MESH: perfil guardado = mesa toda
assert p.endswith("PROFILE=60.0c_0.0c") and "mesh_min=5.0,5.0" in p and "mesh_max=345.0,345.0" in p, p
ad = cal(PROFILE="adaptive", ADAPTIVE=1)  # ramo carto: area da peca + nome
assert ad.endswith("PROFILE=adaptive") and "mesh_min=100.0,120.0" in ad, ad
# ---- torre de purga entra na area adaptativa; sozinha nao vira area ----
TORRE = [[300, 300], [320, 300], [320, 320], [300, 320]]
t = depois(linhas(KAMP, impressora({}, objetos=OBJ, torre=TORRE), ADAPTIVE=1), "_BED_MESH_CALIBRATE")[0]
assert "mesh_min=100.0,120.0" in t and "mesh_max=320.0,320.0" in t, t
t = depois(linhas(KAMP, impressora({}, torre=TORRE), ADAPTIVE=1), "_BED_MESH_CALIBRATE")[0]
assert "mesh_min=5.0,5.0" in t and "mesh_max=345.0,345.0" in t, t

# ---- camara: o M191 nao pode deixar a mesa a 105C ----
ls = linhas(START, impressora({}), ADAPTIVE=1, CHAMBER_TEMP=50, **dict(A, BED_TEMP=80))
i = ls.index("M191 S50.0")
assert ls[i + 1:i + 3] == ["M140 S80.0", "M106 P2 S0"], ls[i:i + 4]
assert any(l.startswith("TEMPERATURE_WAIT SENSOR=heater_bed") for l in ls[i:]), "mesa volta antes do mesh"

# ---- espera da mesa: BED_TEMP=0 nao trava ----
ls = linhas(START, impressora({}), ADAPTIVE=1, **dict(A, BED_TEMP=0))
assert not depois(ls, "TEMPERATURE_WAIT SENSOR=heater_bed")
assert any("ESFRIAR" in l for l in linhas(START, impressora({}, mesa=80.0), **A))

# ---- heat bump pelo material-base ----
for mat, tem in (("ABS-GF", True), ("asa-cf", True), ("PC-ABS", False), ("PLA", False)):
    ls = linhas(START, impressora({}), ADAPTIVE=1, CHAMBER_TEMP=40, **dict(A, MATERIAL=mat))
    assert ("M141 S45.0" in ls) == tem, mat

# ---- eco dos parametros nao leva aspas nem chars que o parser corta ----
# ---- G28 Z repetido: pulado so no adaptativo com Z ja homeado ----
def g28s(adaptive, homed="xyz", carto=False):
    p = impressora({}, carto=carto)
    p["toolhead"] = Obj(homed_axes=homed)
    return linhas(START, p, ADAPTIVE=adaptive, **A).count("G28 Z")
assert (g28s(1), g28s(1, homed=""), g28s(0)) == (1, 2, 2), (g28s(1), g28s(1, homed=""), g28s(0))

# ---- soak so com mesa fria; fatiador e soak_min mandam ----
def soak_min(sv=None, mesa=25.0, **extra):
    ls = linhas(START, impressora(sv or {}, mesa=mesa), ADAPTIVE=1, **dict(A, **extra))
    return len([l for l in ls if l.startswith("G4 P")])
assert soak_min(BED_TEMP=100) == 5 and soak_min(BED_TEMP=60) == 0
assert soak_min(BED_TEMP=100, mesa=98.0) == 0, "mesa ja quente: sem soak"
assert soak_min({"soak_min": 2}) == 2 and soak_min({"soak_min": 0}, BED_TEMP=100) == 0
assert soak_min({"soak_min": 2}, SOAK_TIME=0) == 0 and soak_min(SOAK_TIME=3) == 3


# ---- soak automatico pelo tamanho, descontando o tempo de mesa quente ----
def soak_tam(lado, sv=None, mesa=25.0, quente=(0, 0), bed=60, **extra):
    obj = ([[10, 10], [10 + lado, 10], [10 + lado, 40], [10, 40]],) if lado else ()
    p = impressora(sv or {}, mesa=mesa, objetos=obj)
    p["gcode_macro _K2_MESA_QUENTE"] = Obj(ref=quente[0], minutos=quente[1])
    ls = linhas(START, p, ADAPTIVE=1, **dict(A, BED_TEMP=bed, **extra))
    return len([l for l in ls if l.startswith("G4 P")])


assert (soak_tam(100), soak_tam(150), soak_tam(200), soak_tam(251), soak_tam(320)) == (5, 5, 10, 20, 20)
assert soak_tam(320, mesa=60.0, quente=(60.2, 1)) == 19, "mesa quente ha 1 min: espera o resto"
assert soak_tam(320, mesa=60.0, quente=(60.2, 30)) == 0, "ja pre-aquecida"
assert soak_tam(320, mesa=60.0, quente=(100, 30)) == 20, "tempo contado em outra temperatura nao vale"
assert soak_tam(320, mesa=25.0, quente=(60, 30)) == 20, "mesa esfriou depois da contagem"
assert soak_tam(100, mesa=60.0, quente=(60, 30)) == 0, "peca pequena em mesa ja pre-aquecida"
assert soak_tam(100, bed=100) == 5 and soak_tam(320, bed=100) == 20, "ABS frio: no minimo 5 min"
assert soak_tam(320, sv={"soak_min": 2}) == 2 and soak_tam(320, sv={"soak_min": 0}) == 0
assert soak_tam(320, SOAK_TIME=0) == 0

# ---- contador de mesa quente ----
TICK = corpo("macros/start_print/start_print.cfg", "delayed_gcode _K2_MESA_QUENTE_TICK")


def tick(mesa, ref, minutos):
    p = Obj({"gcode_macro _K2_MESA_QUENTE": Obj(ref=ref, minutos=minutos), "heater_bed": Obj(temperature=mesa)})
    return linhas(TICK, p)


ls = tick(59.8, 60.0, 4)
assert "SET_GCODE_VARIABLE MACRO=_K2_MESA_QUENTE VARIABLE=minutos VALUE=5" in ls and len(ls) == 2, ls
ls = tick(45.0, 25.0, 40)
assert ls[:2] == ["SET_GCODE_VARIABLE MACRO=_K2_MESA_QUENTE VARIABLE=ref VALUE=45.0",
                  "SET_GCODE_VARIABLE MACRO=_K2_MESA_QUENTE VARIABLE=minutos VALUE=0"], ls
assert ls[-1] == "UPDATE_DELAYED_GCODE ID=_K2_MESA_QUENTE_TICK DURATION=60"

# ---- aviso quando a combinacao nao tem Z-offset salvo ----
def avisos(sv):
    return [l for l in linhas(START, impressora(sv), ADAPTIVE=1, **A) if "sem Z-offset salvo" in l]
assert avisos({}) and not avisos({"zoff_pla_textured_pei_plate": 0.1})

# ---- idade da malha: marca depois de medir, avisa so se velha ----
ls = linhas(START, impressora({}), ADAPTIVE=1, **A)
assert ls.index("_K2_MALHA") > ls.index("BED_MESH_CALIBRATE ADAPTIVE=1")
assert "_K2_MALHA" not in linhas(START, impressora({}), ADAPTIVE=0, **A), "perfil salvo nao conta"
IDADE = corpo("macros/start_print/start_print.cfg", "gcode_macro _K2_MALHA_IDADE")


def idade(t0, agora):
    p = Obj({"gcode_macro _K2_MALHA": Obj(t=t0), "toolhead": Obj(estimated_print_time=agora)})
    return [l for l in linhas(IDADE, p) if l.startswith("RESPOND")]


assert idade(1000, 1000 + 45 * 60) and not idade(1000, 1000 + 4 * 60) and not idade(0, 9999999)
assert not set("#;*") & set(idade(1000, 4000)[0].split("MSG=")[1])

eco = depois(linhas(START, impressora({}), ADAPTIVE=1, PLATE='a"b#c;d*e', **A), 'STATUS_MSG PREFIX="[START_PRINT]:" MSG="Start')[0]
assert eco.count('"') == 4 and not set("#;*") & set(eco), eco
print("OK")
