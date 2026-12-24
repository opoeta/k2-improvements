#!/bin/ash
# Moonraker upstream (via DnG-Crafts/K2-Camera): camera no Fluidd (iframe),
# componente spoolman, update_manager e API 1.4 - substitui o build cortado
# da Creality. Backup automatico em /usr/share/moonraker_backup.
# Reverter: parar moonraker, restaurar o backup, iniciar.

set -e
SRC=/mnt/UDISK/.k2cam-src
ZIP=/mnt/UDISK/k2cam.zip
# commit fixo: o que se baixa aqui roda como root; subir o hash so depois de revisar
CAM_SHA=300027747bc4ec4088e3900908c407cd9e3361df
URL="https://github.com/DnG-Crafts/K2-Camera/archive/${CAM_SHA}.zip"
CONF=/usr/share/moonraker/moonraker.conf
MUDOU=0

if ! grep -q "API_VERSION = (1, 4" /usr/share/moonraker/server.py 2>/dev/null; then
    echo "I: baixando K2-Camera (zip via python3)"
    python3 - "$URL" "$ZIP" << 'PYEOF'
import socket, sys, urllib.request
socket.setdefaulttimeout(60)
urllib.request.urlretrieve(sys.argv[1], sys.argv[2])
PYEOF
    rm -rf ${SRC}
    mkdir -p ${SRC}
    python3 -c "import shutil; shutil.unpack_archive('${ZIP}', '${SRC}')"
    /etc/init.d/moonraker stop || true
    if [ ! -e /usr/share/moonraker_backup ]; then
        echo "I: backup do moonraker original em /usr/share/moonraker_backup"
        mv /usr/share/moonraker /usr/share/moonraker_backup
    fi
    rm -rf /usr/share/moonraker
    cp -r ${SRC}/K2-Camera-${CAM_SHA}/moonraker /usr/share/moonraker
    for f in camera.html snapshot.html index.html favicon.ico mylogo.png; do
        cp ${SRC}/K2-Camera-${CAM_SHA}/${f} /usr/share/frontend/${f}
    done
    cp ${SRC}/K2-Camera-${CAM_SHA}/camera.html   /usr/share/fluidd/camera.html
    cp ${SRC}/K2-Camera-${CAM_SHA}/snapshot.html /usr/share/fluidd/snapshot.html
    rm -rf ${ZIP} ${SRC}
    MUDOU=1
    echo "I: moonraker upstream instalado"
fi

# CORS por origem exata (wildcard de IP nao e permitido pelo moonraker 1.4)
sed -i '\|^  \*://10\.10\.1\.\*$|d' ${CONF}
# IP lido da rota: fixo no arquivo, a Central quebrava se o roteador trocasse o endereco
IP=$(ip route get 1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' | head -1)
if [ -n "$IP" ] && ! grep -q "http://${IP}:4408" ${CONF}; then
    sed -i "s|^cors_domains:|cors_domains:\n  http://${IP}:4408\n  http://${IP}|" ${CONF}
    MUDOU=1
    echo "I: cors_domains com origens exatas da LAN"
fi

# Ajustes de moonraker.conf (parse-aware, idempotente):
#  1. REMOVE [update_manager fluidd] — o updater web do Moonraker exige um path
#     gravavel e gerencia a pasta inteira; /usr/share/fluidd e caminho de sistema
#     ("path is not writable") e um update pela UI apagaria a nossa calibra.html.
#     Atualizacao do Fluidd fica por conta da feature fluidd-upstream (k2 update).
#  2. [machine] provider: none — silencia "Unable to find DBus PolKit Interface"
#     (OpenWrt nao tem PolKit; sem systemd nao ha service action API mesmo).
#  3. [update_manager] enable_system_updates: False — silencia "Unable to
#     initialize System Update Provider for distribution: openwrt".
CFGCHG=$(python3 - "$CONF" <<'PYEOF'
import re, sys
p = sys.argv[1]
s = open(p).read(); orig = s

def strip_section(txt, nome):
    linhas = txt.splitlines(keepends=True)
    out, i = [], 0
    while i < len(linhas):
        if linhas[i].strip() == "[%s]" % nome:
            i += 1
            while i < len(linhas) and not linhas[i].lstrip().startswith('['):
                i += 1
        else:
            out.append(linhas[i]); i += 1
    return "".join(out)

s = strip_section(s, "update_manager fluidd")

if re.search(r'(?m)^\[machine\][ \t]*$', s):
    if not re.search(r'(?m)^[ \t]*provider:', s):
        s = re.sub(r'(?m)^\[machine\][ \t]*$', '[machine]\nprovider: none', s, count=1)
    else:
        s = re.sub(r'(?m)^[ \t]*provider:.*$', 'provider: none', s, count=1)
else:
    s += "\n[machine]\nprovider: none\n"

if re.search(r'(?m)^\[update_manager\][ \t]*$', s):
    if not re.search(r'(?m)^[ \t]*enable_system_updates:', s):
        s = re.sub(r'(?m)^\[update_manager\][ \t]*$',
                   '[update_manager]\nenable_system_updates: False', s, count=1)
else:
    s += "\n[update_manager]\nenable_system_updates: False\n"

if s != orig:
    open(p, "w").write(s); print("changed")
PYEOF
)
if [ -n "$CFGCHG" ]; then
    MUDOU=1
    echo "I: moonraker.conf ajustado (removido update_manager fluidd; PolKit e updates de SO silenciados)"
fi

# Spoolman: componente cliente aponta para o servidor Docker na LAN
# (o servidor roda em 10.10.1.254:7912 - NAS). O proxy do Moonraker
# permite a Central falar a API sem CORS.
if ! grep -q '^\[spoolman\]' ${CONF}; then
    cat >> ${CONF} <<'SPOOL'

[spoolman]
server: http://10.10.1.254:7912
sync_rate: 5
SPOOL
    MUDOU=1
    echo "I: [spoolman] apontando para http://10.10.1.254:7912"
fi

# spoolman_admin: componente proprio que expoe endpoints para configurar o
# servidor Spoolman pela interface (sem editar arquivos) e escanear a rede.
# Copiado para components/ e ativado via secao [spoolman_admin] no conf.
FEAT_DIR=$(dirname "$0")
if [ -f "${FEAT_DIR}/spoolman_admin.py" ]; then
    cp "${FEAT_DIR}/spoolman_admin.py" /usr/share/moonraker/components/spoolman_admin.py
    echo "I: componente spoolman_admin.py copiado"
fi
if [ -f "${FEAT_DIR}/k2_info.py" ]; then
    cp "${FEAT_DIR}/k2_info.py" /usr/share/moonraker/components/k2_info.py
    echo "I: componente k2_info.py copiado"
fi
# k2_resonances: expoe os CSVs de TEST_RESONANCES/SHAPER_CALIBRATE (/tmp)
# via REST para a Central desenhar os graficos de ressonancia no navegador.
if [ -f "${FEAT_DIR}/k2_resonances.py" ]; then
    cp "${FEAT_DIR}/k2_resonances.py" /usr/share/moonraker/components/k2_resonances.py
    echo "I: componente k2_resonances.py copiado"
fi
if ! grep -q '^\[k2_resonances\]' ${CONF}; then
    cat >> ${CONF} <<'JRES'

[k2_resonances]
JRES
    MUDOU=1
    echo "I: [k2_resonances] ativado (graficos de ressonancia via REST)"
fi
# k2_cfs_edit: edita material/cor de slot do CFS gravando nos JSONs do
# firmware (os mesmos que a tela usa) — sincroniza tela/Creality Print/Orca.
if [ -f "${FEAT_DIR}/k2_cfs_edit.py" ]; then
    cp "${FEAT_DIR}/k2_cfs_edit.py" /usr/share/moonraker/components/k2_cfs_edit.py
    echo "I: componente k2_cfs_edit.py copiado"
fi
if ! grep -q '^\[k2_cfs_edit\]' ${CONF}; then
    cat >> ${CONF} <<'JCFS'

[k2_cfs_edit]
JCFS
    MUDOU=1
    echo "I: [k2_cfs_edit] ativado (edicao de slot gravada no firmware)"
fi
if ! grep -q '^\[k2_info\]' ${CONF}; then
    cat >> ${CONF} <<'JINFO'

[k2_info]
JINFO
    MUDOU=1
    echo "I: [k2_info] ativado (versao do firmware da impressora)"
fi
# k2_diario: registra pausas/erros da impressao e trocas por slot (so observa).
if [ -f "${FEAT_DIR}/k2_diario.py" ]; then
    cp "${FEAT_DIR}/k2_diario.py" /usr/share/moonraker/components/k2_diario.py
    echo "I: componente k2_diario.py copiado"
    MUDOU=1
    if ! grep -q '^\[k2_diario\]' ${CONF}; then
        printf '\n[k2_diario]\n' >> ${CONF}
        echo "I: [k2_diario] ativado (diario de falhas)"
    fi
fi

# k2_dxc2: ativa/desativa o perfil DXC2 no [box] do box.cfg (stock<->DXC2,
# com backup) e edita chaves de calibracao. Gerencia o include do dxc2.cfg.
if [ -f "${FEAT_DIR}/k2_dxc2.py" ]; then
    cp "${FEAT_DIR}/k2_dxc2.py" /usr/share/moonraker/components/k2_dxc2.py
    echo "I: componente k2_dxc2.py copiado"
fi
if ! grep -q '^\[k2_dxc2\]' ${CONF}; then
    cat >> ${CONF} <<'JDXC2'

[k2_dxc2]
JDXC2
    MUDOU=1
    echo "I: [k2_dxc2] ativado (toggle do perfil DXC2 no box.cfg)"
fi
# k2_abort: expoe o endpoint force_stop_homing (feature abort_homing) via
# REST, pra a Central disparar o "Parar Homing".
if [ -f "${FEAT_DIR}/k2_abort.py" ]; then
    cp "${FEAT_DIR}/k2_abort.py" /usr/share/moonraker/components/k2_abort.py
    echo "I: componente k2_abort.py copiado"
fi
if ! grep -q '^\[k2_abort\]' ${CONF}; then
    cat >> ${CONF} <<'JABRT'

[k2_abort]
JABRT
    MUDOU=1
    echo "I: [k2_abort] ativado (Parar Homing via REST)"
fi
if ! grep -q '^\[spoolman_admin\]' ${CONF}; then
    cat >> ${CONF} <<'SPADM'

[spoolman_admin]
SPADM
    MUDOU=1
    echo "I: [spoolman_admin] ativado (config + scan de rede pela interface)"
fi
# k2_features: liga/desliga pela Central os recursos avancados que TROCAM
# arquivo do Klipper (axis_twist, save-config-restart) - com backup, status e
# restart automatico. Zero SSH. Precisa saber a raiz do repo p/ achar os .py
# fonte: FEAT_DIR e features/moonraker-upgrade -> repo = dois niveis acima.
if [ -f "${FEAT_DIR}/k2_features.py" ]; then
    DST=/usr/share/moonraker/components/k2_features.py
    if ! cmp -s "${FEAT_DIR}/k2_features.py" "$DST" 2>/dev/null; then
        cp "${FEAT_DIR}/k2_features.py" "$DST"
        MUDOU=1
        echo "I: componente k2_features.py copiado/atualizado"
    fi
fi
REPO_ROOT=$(readlink -f "${FEAT_DIR}/../..")
if ! grep -q '^\[k2_features\]' ${CONF}; then
    cat >> ${CONF} <<JFEAT

[k2_features]
repo: ${REPO_ROOT}
JFEAT
    MUDOU=1
    echo "I: [k2_features] ativado (toggle de recursos avancados pela Central, repo=${REPO_ROOT})"
else
    # mantem o repo: em dia caso o caminho do clone tenha mudado
    python3 - "$CONF" "$REPO_ROOT" <<'PYEOF'
import re, sys
p, repo = sys.argv[1], sys.argv[2]
s = open(p).read(); orig = s
def sub_repo(m):
    body = m.group(0)
    if re.search(r'(?m)^repo:', body):
        body = re.sub(r'(?m)^repo:.*$', 'repo: ' + repo, body, count=1)
    else:
        body = body.rstrip('\n') + '\nrepo: ' + repo + '\n'
    return body
s = re.sub(r'(?ms)^\[k2_features\][ \t]*\n(?:(?!^\[).*\n?)*', sub_repo, s, count=1)
if s != orig:
    open(p, 'w').write(s); print('repo atualizado')
PYEOF
fi

if [ "$MUDOU" = "0" ]; then
    echo "I: moonraker upstream ja instalado e configurado - nada a fazer"
    exit 0
fi

/etc/init.d/moonraker restart || /etc/init.d/moonraker start

python3 << 'PYEOF'
import json, time, urllib.request
for _ in range(30):
    try:
        json.load(urllib.request.urlopen("http://127.0.0.1:7125/server/info", timeout=3))
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("E: moonraker nao subiu em 60s - rode o restore se necessario")
try:
    req = urllib.request.Request(
        "http://127.0.0.1:7125/server/webcams/item?name=K2 Plus", method="DELETE")
    urllib.request.urlopen(req, timeout=5)
    print("I: registro antigo 'K2 Plus' (webrtc-creality) removido do DB")
except Exception:
    pass
print("I: moonraker upstream ativo - camera no Fluidd via [webcam Default]")
PYEOF
