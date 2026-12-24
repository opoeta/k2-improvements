#!/bin/ash
# ============================================================
# Instalador k2-improvements SEM Cartographer - K2 Plus (K2 Plus)
# v3 - FIRMWARE 1.1.6.x / 1.1.7.x / 1.1.8.x (validado no 1.1.8.0)
#
# No 1.1.6.x em diante a Creality ja embute Moonraker (7125) e Fluidd
# (4408) de fabrica. Por isso esta versao NAO instala:
#   entware, better-root, better-init, moonraker, fluidd
# (redundantes ou conflitantes com os servicos stock).
#
# Instala apenas: screws_tilt_adjust + macros (start_print,
# bed_mesh/MESH_IF_NEEDED, M191, overrides).
# ============================================================

set -e

SCRIPT_DIR=$(readlink -f $(dirname ${0}))
CFG=/mnt/UDISK/printer_data/config

# Nao mexe na impressora no meio de um print: os passos reiniciam o Klipper.
# Moonraker fora do ar = segue (e justamente quando se precisa reinstalar).
if python3 -c "import json,sys,urllib.request;s=json.load(urllib.request.urlopen('http://127.0.0.1:7125/printer/objects/query?print_stats=state',timeout=5))['result']['status']['print_stats']['state'];sys.exit(0 if s in ('printing','paused') else 1)" 2>/dev/null; then
    echo "E: ha uma impressao em andamento ou pausada. Termine ou cancele antes de atualizar."
    exit 1
fi

# ---------- 0. Sanidade: dependencias stock das macros ----------
echo "==> Verificando macros stock exigidas pelo START_PRINT..."
for M in BOX_START_PRINT BOX_NOZZLE_CLEAN BOX_GO_TO_EXTRUDE_POS z_tilt; do
    if ! grep -rq "$M" ${CFG}/*.cfg; then
        echo "E: '$M' nao encontrado nos cfg stock - firmware mudou algo."
        echo "   Abortando por seguranca. Mande esta saida pro Claude."
        exit 1
    fi
done
echo "    OK - BOX_* e z_tilt presentes"

# Rodizio de backups: ficam os 10 mais novos de cada tipo; os demais vao para
# backups-antigos/ (nada e apagado).
arquiva() {
    ( cd "$1" 2>/dev/null || exit 0
      ls -t $2 2>/dev/null | tail -n +11 | while read -r F; do
          mkdir -p backups-antigos && mv -f "$F" backups-antigos/
      done ) || true
}
arquiva "$CFG" 'printer-2*.cfg'
arquiva "$CFG" 'box.cfg.bak*'
arquiva /mnt/UDISK 'backup-config-*.tar.gz'

# ---------- 1. Symlinks de compatibilidade ----------
# No 1.1.6.x/1.1.7.x /root vem vazio; os install.sh esperam ~/printer_data
# e ~/klipper (layout que o better-root criava nos firmwares antigos).
echo "==> Criando symlinks de compatibilidade em /root..."
[ -e /root/printer_data ] || ln -s /mnt/UDISK/printer_data /root/printer_data
[ -e /root/klipper ]      || ln -s /usr/share/klipper      /root/klipper
ls -la /root/

# ---------- 2. Features (cada install reinicia o klipper) ----------
# Cada passo reinicia so o processo do Klipper; sem o FIRMWARE_RESTART o proximo
# home pode andar ao contrario. Roda tambem se um passo falhar no meio (set -e).
# Os install.sh pulam o reinicio proprio (K2_NO_RESTART); um so no fim carrega tudo.
export K2_NO_RESTART=1
reset_final() {
    echo "==> Reiniciando o Klipper (uma vez)..."
    /etc/init.d/klipper restart || true
    echo "==> FIRMWARE_RESTART final..."
    sleep 15
    python3 ${SCRIPT_DIR}/scripts/mcu_reset.py || echo "W: DESLIGUE e religue na chave antes de qualquer home."
}
trap reset_final EXIT
trap 'exit 1' INT TERM HUP

run_step() {
    echo ""
    echo "============================================"
    echo "==> Instalando: ${1}"
    echo "============================================"
    sh ${SCRIPT_DIR}/${2}
}

run_step screws_tilt_adjust features/screws_tilt_adjust/install.sh
# acelera a viagem entre os pontos do mesh/z_tilt (bed_mesh 100->600, z_tilt
# 300->600) sem tirar pontos - patch idempotente no printer.cfg stock
run_step probe_speed        features/probe-speed/install.sh
run_step macros/bed_mesh    features/macros/bed_mesh/install.sh
run_step macros/m191        features/macros/m191/install.sh
run_step macros/start_print features/macros/start_print/install.sh
run_step macros/overrides   features/macros/overrides/install.sh
run_step macros/nivela      features/macros/nivela_parafusos/install.sh
# blindagem do bug key171/key60 (BOX_SET_PRE_LOADING com ADDR/NUM vazios)
run_step macros/box_guard   features/macros/box_guard/install.sh
# sync de filamentos CFS -> OrcaSlicer (objeto [mmu] simulado, lido via Moonraker)
run_step macros/orca_sync   features/macros/orca-filament-sync/install.sh
# camera legada (registro webrtc-creality no DB) - substituida pelo
# moonraker-upgrade, que traz a [webcam Default] via iframe
#run_step camera             features/camera/install.sh
# os dois passos que baixam da internet: falha num deles nao pula os demais
MOONRAKER_FALHOU=0
FLUIDD_FALHOU=0
run_step moonraker_upgrade  features/moonraker-upgrade/install.sh || MOONRAKER_FALHOU=1
# ultima release oficial do Fluidd (fluidd-core) no lugar do build da Creality;
# ja reinstala a nivela_web por cima — o run_step seguinte fica como garantia
# falha de download deixa o Fluidd atual; o update sai com erro no fim, pra ser repetido
run_step fluidd_upstream    features/fluidd-upstream/install.sh || FLUIDD_FALHOU=1
run_step nivela_web         features/nivela_web/install.sh
# camera no Fluidd (WebRTC) - depois do fluidd_upstream pra nao ser sobrescrita
run_step camera_fix         features/camera-fix/install.sh
# seguranca do probe stock: anti-arrasto do bico no _HOME_Z/SAFE_MOVE_Z
run_step prtouch_safe_xy    features/prtouch_safe_xy/install.sh
# BED_MESH_SCALE: escala o mesh ativo (o PR Touch exagera a curvatura da mesa);
# o START_PRINT so chama se mesh_scale < 1.0 estiver no k2_vars.cfg
run_step mesh_scale         features/mesh_scale/install.sh
# START_PRINT cancelavel (so ativa se o firmware expor a API de cancel >=1.1.5.5)
run_step fast_stop          features/start_print_fast_stop/install.sh
# backend do "Parar Homing" (patch fail-open no webhooks.py; nao-fatal)
run_step abort_homing       features/abort_homing/install.sh
# fix do "Unknown command" apos o print (patch fail-open no virtual_sdcard.py)
run_step vsd_guard          features/virtual-sdcard-guard/install.sh
# scanner de footprint da 1a camada (alimenta mesh adaptativo + KAMP) - antes do kamp
run_step prime_tower        features/prime_tower/install.sh
# DXC2: disponibiliza o dxc2.cfg INERTE (ativado/desativado pelo painel DXC2)
run_step dxc2               features/dxc2/install.sh

# ---------- OPCIONAIS (descomente para instalar) ----------
# Purga adaptativa KAMP (LINE_PURGE) - exige Label objects no slicer
run_step kamp               features/kamp-adaptive-purge/install.sh

# ---------- Reset dos motores/MCU ----------
trap - EXIT INT TERM HUP
reset_final
[ "$MOONRAKER_FALHOU" = 0 ] || echo "E: o moonraker_upgrade FALHOU; o resto foi instalado. Rode k2 update de novo."
[ "$FLUIDD_FALHOU" = 0 ] || echo "E: o Fluidd NAO foi atualizado; o resto foi instalado. Rode k2 update de novo."
[ "$MOONRAKER_FALHOU$FLUIDD_FALHOU" = 00 ] || exit 1

echo ""
echo "============================================"
echo " Instalacao concluida! (firmware 1.1.6.x a 1.1.8.x)"
echo " Fluidd stock: http://$(ip route get 1 2>/dev/null | awk '{print $7; exit}'):4408"
echo ""
echo " Instalado: SCREWS_TILT_CALCULATE, START_PRINT,"
echo " MESH_IF_NEEDED, M191, overrides (forced_leveling off)"
echo ""
echo " PROXIMO PASSO: gcode inicial no slicer:"
echo " START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single] CHAMBER_TEMP=[overall_chamber_temperature] MATERIAL={filament_type[initial_tool]} CURR_BED_TYPE=\"{curr_bed_type}\" ADAPTIVE=1"
echo "============================================"
