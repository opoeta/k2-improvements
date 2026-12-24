#!/bin/sh
# Rotas antigas do upstream (cartographer, better-init, moonraker): so firmware 1.1.3.13/1.1.5.2.
# Com o fork instalado (ou firmware mais novo) elas trocam arquivos do Klipper e desfazem o k2.
# uso: sh guarda_rota_antiga.sh <raiz do repo>
. "$1/installer/detect/printer_fw.sh"
FW=$(detect_printer_fw)
if [ -f /mnt/UDISK/.k2-version ] || { [ "$FW" != unknown ] && ! is_supported_fw "$FW"; }; then
    echo "E: instalador antigo, nao serve nesta impressora (firmware $FW). Use: k2 update"
    exit 1
fi
