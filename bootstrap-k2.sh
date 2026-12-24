#!/bin/sh
# ============================================================
# bootstrap-k2.sh - roda NA IMPRESSORA (K2 Plus)
# Baixa o pacote k2-improvements direto do GitHub,
# extrai em /mnt/UDISK e roda a verificacao (padrao) ou a
# instalacao (argumento "install").
#
# Uso na impressora:
#   sh bootstrap-k2.sh              -> so verifica
#   sh bootstrap-k2.sh install      -> verifica e instala
#
# O firmware stock do K2 Plus nao tem wget nem curl; o download
# cai no python3 (urllib), que sempre existe no firmware.
# ============================================================

set -e

REPO="${2:-opoeta/k2-improvements}"
MODO="${1:-verificar}"
VERFILE=/mnt/UDISK/.k2-version

DEST=/mnt/UDISK/k2-improvements
TGZ=/mnt/UDISK/k2imp-k2.tar.gz

if [ "$MODO" = "install" ]; then
    # Nao mexe na impressora no meio de um print: os passos reiniciam o Klipper.
    # Moonraker fora do ar = segue (e justamente quando se precisa reinstalar).
    if python3 -c "import json,sys,urllib.request;s=json.load(urllib.request.urlopen('http://127.0.0.1:7125/printer/objects/query?print_stats=state',timeout=5))['result']['status']['print_stats']['state'];sys.exit(0 if s in ('printing','paused') else 1)" 2>/dev/null; then
        echo "E: ha uma impressao em andamento ou pausada. Termine ou cancele antes de atualizar."
        exit 1
    fi
fi

# Baixa exatamente o commit que sera registrado como versao (sem corrida com um push no
# meio). Sem resposta da API, cai no main e nao grava versao.
SHA=$(python3 -c "import json,urllib.request;print(json.load(urllib.request.urlopen('https://api.github.com/repos/${REPO}/commits/main',timeout=30))['sha'])" 2>/dev/null || true)
URL="https://github.com/${REPO}/archive/${SHA:-refs/heads/main}.tar.gz"

echo "==> Baixando ${URL}"

baixar() {
    # 1) curl (existe se Entware ja foi instalado antes)
    if command -v curl >/dev/null 2>&1; then
        curl -sSL -o "$TGZ" "$URL" && return 0
    fi
    # 2) wget real (Entware) ou busybox wget
    if command -v wget >/dev/null 2>&1; then
        wget -q -O "$TGZ" "$URL" 2>/dev/null && return 0
    fi
    # 3) python3 urllib - sempre presente no firmware stock
    if command -v python3 >/dev/null 2>&1; then
        python3 - "$URL" "$TGZ" << 'PYEOF' && return 0
import socket, sys, urllib.request
socket.setdefaulttimeout(60)
# com verificacao de certificado: o que se baixa aqui roda como root
urllib.request.urlretrieve(sys.argv[1], sys.argv[2])
PYEOF
    fi
    return 1
}

if ! baixar; then
    echo "E: download falhou por todos os metodos (curl/wget/python3)."
    echo "   Verifique se a impressora tem acesso a internet e a data/hora certa (TLS)."
    exit 1
fi

echo "==> Extraindo em ${DEST}"
# So apaga a instalacao atual DEPOIS de extrair inteiro: os cfgs do Klipper sao
# links pra dentro dela, e um tarball truncado deixava a impressora sem subir.
rm -rf "$DEST.tmp"
mkdir -p "$DEST.tmp"
tar xzf "$TGZ" -C "$DEST.tmp"
# o tarball do GitHub extrai como <repo>-main/
[ -f "$DEST.tmp"/*/no-carto-k2.sh ] || { echo "E: pacote incompleto - nada foi apagado."; exit 1; }
# troca por rename: uma queda de energia no meio nao apaga a instalacao antiga
rm -rf "$DEST.old"
[ ! -e "$DEST" ] || mv "$DEST" "$DEST.old"
mv "$DEST.tmp"/*/ "$DEST"
rm -rf "$DEST.tmp" "$DEST.old" "$TGZ"
chmod +x "$DEST"/*.sh 2>/dev/null || true

echo "==> Rodando pre-verificacao"
sh "$DEST/verifica-k2.sh"

if [ "$MODO" = "install" ]; then
    echo ""
    echo "==> Modo install: iniciando instalacao em 5 segundos (Ctrl+C para abortar)"
    sleep 5
    sh "$DEST/no-carto-k2.sh"
    # registra a versao instalada e instala/atualiza o comando k2
    SHA=$(printf '%.12s' "$SHA")
    [ -n "$SHA" ] && echo "$SHA" > $VERFILE
    cp -f "$DEST/k2" /usr/bin/k2 && chmod +x /usr/bin/k2
    echo "==> Comando k2 instalado (versao ${SHA:-desconhecida})"
    echo "    Proximos updates: ssh root@IP k2 update"
else
    echo ""
    echo "==> Somente verificacao executada. Para instalar:"
    echo "    sh $DEST/no-carto-k2.sh"
fi
