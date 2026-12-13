#!/usr/bin/env python3
"""python3 test_resume_guard.py - renderiza o RESUME_EXTERNAL_PROCESS do box_guard com o
jinja2 do Klipper (delimitadores { }). Precisa de jinja2: roda no python da impressora."""
import os
import re
from types import SimpleNamespace as NS

import jinja2

cfg = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "box_guard.cfg"),
           encoding="utf-8").read()
corpo = cfg.split("[gcode_macro RESUME_EXTERNAL_PROCESS]\ngcode:\n", 1)[1]
tpl = jinja2.Environment("{%", "%}", "{", "}").from_string(re.split(r"^\[", corpo, flags=re.M)[0])


def cmds(pausado):
    out = tpl.render(printer=NS(pause_resume=NS(is_paused=pausado)),
                     action_respond_info=lambda m: "")
    return [l.strip() for l in out.splitlines() if l.strip()]


assert cmds(True) == ["BOX_ERROR_RESUME_PROCESS", "RESUME_EXTERNAL"]
assert cmds(False) == ["BOX_ERROR_RESUME_PROCESS"]
print("OK")
