#!/usr/bin/env python3
"""python3 test_dxc2.py - renderiza as macros com o jinja2 do Klipper (delimitadores { })."""
import os
import re
import sys

try:
    import jinja2
except ImportError:
    sys.exit("falta jinja2: pip install -r requirements-dev.txt")

CFG = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dxc2.cfg"), encoding="utf-8").read()
ENV = jinja2.Environment("{%", "%}", "{", "}")


class Obj(dict):
    __getattr__ = dict.__getitem__


def render(secao, printer, **params):
    corpo = CFG.split("[%s]\n" % secao)[1]
    corpo = corpo.split("gcode:\n", 1)[1]
    corpo = re.split(r"^\[", corpo, flags=re.M)[0]
    corpo = "\n".join(l for l in corpo.splitlines() if not l.lstrip().startswith("#"))
    return ENV.from_string(corpo).render(printer=printer, params=Obj(params),
                                         action_respond_info=lambda m: "",
                                         action_raise_error=lambda m: "")


def printer(detectado=True, ligado=False, antes=0, estado="standby"):
    return Obj({
        "filament_switch_sensor filament_sensor": Obj(filament_detected=detectado, enabled=ligado),
        "gcode_macro DXC2_END_UNLOAD": Obj(attempts=0, sensor_antes=antes),
        "gcode_macro _BOX_PURGE_ON_CHANGE": Obj(),
        "print_stats": Obj(state=estado),
        "pause_resume": Obj(resume_err=None),
        "box": Obj(enable=1, filament=1),
        "toolhead": Obj(homed_axes="xyz"),
    })


# sensor volta como estava (desligado continua desligado, ligado continua ligado)
for antes in (0, 1):
    assert "VALUE=%d" % antes in render("gcode_macro DXC2_END_UNLOAD", printer(ligado=bool(antes)))
    assert "ENABLE=%d" % antes in render("delayed_gcode DXC2_RESTORE_FILAMENT_SENSOR", printer(antes=antes))
assert "ENABLE=1" not in render("gcode_macro CODEX_REQUIRE_FILAMENT", printer())

# so registra o slot se o filamento chegou
ok = render("gcode_macro _DXC2_CONFIRMA_CARGA", printer(), SLOT="T2A")
assert "VALUE='\"T2A\"'" in ok and "VARIABLE=troca" in ok, ok
ruim = render("gcode_macro _DXC2_CONFIRMA_CARGA", printer(detectado=False), SLOT="T2A")
assert "VALUE='\"\"'" in ruim and "VARIABLE=troca" not in ruim, ruim
print("OK")
