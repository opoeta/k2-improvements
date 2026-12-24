#!/bin/ash
# Instala o NOSSO Fluidd (opoeta/fluidd, branch k2-central: base Rcpilot33/fluidd
# v1.38.3 = fluidd-core + cards K2 de CFS/ventoinhas + item "Central") por cima
# do build da Creality em /usr/share/fluidd (porta 4408), e o componente
# Moonraker k2_device (cards K2) adaptado ao DXC2.
#
# - Release FIXA (tag + sha256): o zip so entra se o hash bater. TLS verificado.
#   Subir de versao = trocar TAG e SHA abaixo depois de revisar a release.
# - Idempotente: se o release_info.json local ja for owner/TAG, nao baixa de novo.
# - Backup do build da Creality em /usr/share/fluidd_backup (so na 1a vez).
# - Preserva camera.html/snapshot.html e reinstala a Central (calibra.html +
#   redirect nivela.html, via nivela_web) por cima do fluidd novo.
# - O firmware stock nao tem curl/wget: download via python3 (urllib).
#
# VOLTAR AO FLUIDD OFICIAL (fluidd-core, ultima release, sem os cards K2):
#   touch /mnt/UDISK/.k2-fluidd-oficial && k2 update
#   (para voltar ao nosso: rm /mnt/UDISK/.k2-fluidd-oficial && k2 update)
#   O k2_device continua instalado: inofensivo (so le a 9999), o Fluidd oficial nao o usa.
# VOLTAR AO BUILD DA CREALITY:
#   rm -rf /usr/share/fluidd && cp -r /usr/share/fluidd_backup /usr/share/fluidd
#
# K2_NO_RESTART: este script nunca reinicia o Klipper. Reinicia so o Moonraker,
# e so quando algo mudou (sem isso o componente k2_device nao carrega).

set -e

SCRIPT_DIR=$(readlink -f $(dirname $0))
DEST=/usr/share/fluidd
BKP=/usr/share/fluidd_backup
ZIP=/mnt/UDISK/fluidd-k2.zip
TMP=/mnt/UDISK/.fluidd-new
CONF=/usr/share/moonraker/moonraker.conf
COMP=/usr/share/moonraker/components
MUDOU=0

OWNER=opoeta
TAG=v1.38.3-k2.6
SHA=88556eb5a21c973d23abe9927bd580bbc686c50572b1b66d546a82643190454d
if [ -f /mnt/UDISK/.k2-fluidd-oficial ]; then
    OWNER=fluidd-core
    SHA=""
    TAG=$(python3 -c "import json,ssl,urllib.request;print(json.load(urllib.request.urlopen('https://api.github.com/repos/fluidd-core/fluidd/releases/latest',timeout=30,context=ssl.create_default_context()))['tag_name'])" 2>/dev/null || true)
    if [ -z "$TAG" ]; then
        echo "E: sem acesso a ultima release do fluidd-core - nada alterado"
        exit 1
    fi
    echo "I: /mnt/UDISK/.k2-fluidd-oficial presente - instalando o Fluidd OFICIAL ${TAG}"
fi
URL="https://github.com/${OWNER}/fluidd/releases/download/${TAG}/fluidd.zip"

# ---------- versao local (release_info.json) x alvo ----------
LOCAL=""
if [ -f ${DEST}/release_info.json ]; then
    LOCAL=$(python3 -c "import json;d=json.load(open('${DEST}/release_info.json'));print(d.get('project_owner','')+'/'+d.get('version',''))" 2>/dev/null || true)
fi
echo "I: fluidd local: ${LOCAL:-nenhum (build da Creality)} | alvo: ${OWNER}/${TAG}"

if [ "$LOCAL" != "${OWNER}/${TAG}" ]; then
    # ---------- download (TLS verificado) + sha256 ----------
    echo "I: baixando ${URL}"
    python3 - "$URL" "$ZIP" "$SHA" << 'PYEOF'
import hashlib, shutil, socket, ssl, sys, urllib.request
url, dest, sha = sys.argv[1:4]
socket.setdefaulttimeout(120)
with urllib.request.urlopen(url, context=ssl.create_default_context()) as r, open(dest, "wb") as f:
    shutil.copyfileobj(r, f)
with open(dest, "rb") as f:
    got = hashlib.sha256(f.read()).hexdigest()
if sha and got != sha:
    sys.exit("E: sha256 do fluidd.zip nao confere (%s) - abortando sem tocar no atual" % got)
print("I: sha256 " + got)
PYEOF

    # ---------- extrai num diretorio temporario e valida antes de trocar ----------
    rm -rf ${TMP}
    mkdir -p ${TMP}
    python3 -c "import shutil; shutil.unpack_archive('${ZIP}', '${TMP}', 'zip')"
    if [ ! -f ${TMP}/index.html ]; then
        echo "E: fluidd.zip inesperado (sem index.html) - abortando sem tocar no atual"
        rm -rf ${TMP} ${ZIP}
        exit 1
    fi

    # ---------- backup do build da Creality (so na 1a vez) e troca ----------
    if [ ! -e ${BKP} ]; then
        echo "I: backup do fluidd da Creality em ${BKP}"
        cp -r ${DEST} ${BKP}
    fi
    rm -rf ${DEST}
    mv ${TMP} ${DEST}
    rm -f ${ZIP}

    # ---------- repoe os extras da K2 Plus por cima do fluidd novo ----------
    for f in camera.html snapshot.html; do
        [ -f ${BKP}/$f ] && cp ${BKP}/$f ${DEST}/$f && echo "I: ${f} preservado"
    done
    MUDOU=1
    echo "I: fluidd ${OWNER}/${TAG} instalado em ${DEST}"
else
    echo "I: fluidd ja esta em ${OWNER}/${TAG}"
fi
# calibra.html + redirect nivela.html (barato; garante mesmo sem troca do fluidd)
sh ${SCRIPT_DIR}/../nivela_web/install.sh

# ---------- componente k2_device (cards K2 do Fluidd) ----------
if ! cmp -s ${SCRIPT_DIR}/k2_device.py ${COMP}/k2_device.py 2>/dev/null; then
    cp ${SCRIPT_DIR}/k2_device.py ${COMP}/k2_device.py
    MUDOU=1
    echo "I: componente k2_device.py copiado/atualizado"
fi
if ! grep -q '^\[k2_device\]' ${CONF}; then
    cat >> ${CONF} <<'JK2DEV'

[k2_device]
JK2DEV
    MUDOU=1
    echo "I: [k2_device] ativado (cards K2 de CFS e ventoinhas no Fluidd)"
fi

if [ "$MUDOU" = "1" ]; then
    # reinicia so o Moonraker (carrega o k2_device); o Klipper nao e tocado
    /etc/init.d/moonraker restart 2>/dev/null || true
else
    echo "I: fluidd e k2_device ja em dia - nada a fazer"
fi

echo "I: Fluidd: http://IP:4408 (Ctrl+F5) - menu lateral 'Central' abre a calibra.html"
