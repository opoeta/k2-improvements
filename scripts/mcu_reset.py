#!/usr/bin/env python3
"""FIRMWARE_RESTART no fim da instalacao.

Cada feature reinicia so o processo do Klipper. Os controladores de motor guardam a
direcao antiga e o home seguinte pode andar ao contrario (batida da mesa, 07/12/2026;
ver features/motor-state-guard). So reseta depois dos motores prontos.
"""
import json
import sys
import time
import urllib.request


def _get(base, path):
    try:
        return json.load(urllib.request.urlopen(base + path, timeout=5))["result"]
    except Exception:
        return {}


def main(base="http://127.0.0.1:7125", espera=180, pausa=3):
    fim = time.time() + espera
    while time.time() < fim:
        estado = _get(base, "/printer/info").get("state")
        if estado in ("shutdown", "error"):
            break
        if estado == "ready":
            q = _get(base, "/printer/objects/query?motor_control=motor_ready")
            if q.get("status", {}).get("motor_control", {}).get("motor_ready"):
                break
        time.sleep(pausa)
    # alguem comecou um print durante a instalacao: resetar agora mataria a peca
    estado = _get(base, "/printer/objects/query?print_stats=state")
    if estado.get("status", {}).get("print_stats", {}).get("state") in ("printing", "paused"):
        print("W: impressao em andamento - FIRMWARE_RESTART nao enviado")
        return 1
    # no estouro do tempo reseta do mesmo jeito: e o que recupera os motores
    try:
        req = urllib.request.Request(base + "/printer/firmware_restart", data=b"", method="POST")
        urllib.request.urlopen(req, timeout=60)
    except Exception as e:
        print("W: FIRMWARE_RESTART falhou: %s" % e)
        return 1
    print("I: FIRMWARE_RESTART enviado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
