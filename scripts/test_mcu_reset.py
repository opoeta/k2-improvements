#!/usr/bin/env python3
"""python scripts/test_mcu_reset.py - Moonraker falso, sem impressora."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import mcu_reset

chamadas = []
estados = []
impressao = ["standby"]


class H(BaseHTTPRequestHandler):
    def _ok(self, result):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"result": result}).encode())

    def do_GET(self):
        if self.path == "/printer/info":
            self._ok({"state": estados.pop(0) if len(estados) > 1 else estados[0]})
        elif "print_stats" in self.path:
            self._ok({"status": {"print_stats": {"state": impressao[0]}}})
        else:
            chamadas.append("motor")
            pronto = chamadas.count("motor") > 1
            self._ok({"status": {"motor_control": {"motor_ready": pronto}}})

    def do_POST(self):
        chamadas.append(self.path)
        self._ok("ok")

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % srv.server_port

# espera ficar ready E motores prontos antes de resetar, uma vez so
estados[:] = ["startup", "ready"]
assert mcu_reset.main(base, espera=10, pausa=0) == 0
assert chamadas == ["motor", "motor", "/printer/firmware_restart"], chamadas

# shutdown: reseta direto
chamadas.clear()
estados[:] = ["shutdown"]
assert mcu_reset.main(base, espera=10, pausa=0) == 0
assert chamadas == ["/printer/firmware_restart"], chamadas

# print em andamento: nao reseta
chamadas.clear()
impressao[0] = "printing"
assert mcu_reset.main(base, espera=10, pausa=0) == 1
assert chamadas == [], chamadas

srv.shutdown()
print("OK")
