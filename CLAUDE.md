# K2 Plus — Creality K2 Plus (fork k2-improvements)

Fork de melhorias para a K2 Plus "K2 Plus": Klipper + Moonraker upstream, **Central de Calibração**
web completa, integração CFS ↔ Spoolman.

## Como falar comigo

- **Português do Brasil.** Aja direto, **sem pedir confirmação**.
- Entregue **arquivos completos**, prontos pra colar. **Não use `vi`** — edite com as ferramentas
  ou `cat > arquivo << 'EOF'`.
- Código Klipper/macro: **sem acentos** (o parser da Creality quebra). E **nunca `;` `#`
  ou `*` dentro de `MSG="..."`** de RESPOND/M117 — o parser de gcode corta comentário
  nesses chars **ignorando aspas** → "Malformed command" e a macro morre no meio.
- **Preserve toda a lógica e os comentários existentes** ao modificar arquivos.
- UI compacta. Nada de botões ou telas gigantes.

## Onde as coisas estão

- **K2 Plus** (K2 Plus): `10.10.1.240` — firmware Creality **1.1.7.0** (ver `docs/FIRMWARE-1.1.7.0.md`), placa `CR0CN240110C10`
  - Fluidd **:4408** · Moonraker **:7125** · API stock Creality **:80** e WebSocket **:9999**
  - Fluidd = **nosso fork** `opoeta/fluidd` (branch `k2-central`, base Rcpilot33 v1.38.3, release com
    tag+sha256 fixos em `features/fluidd-upstream/install.sh`): item "Central" (iframe da `calibra.html`)
    e cards K2 via componente `k2_device` (Load = `T<n>`, Unload = `DXC2_END_UNLOAD`; RFID/edicao so
    na Central). Voltar ao oficial: `touch /mnt/UDISK/.k2-fluidd-oficial && k2 update`.
  - Clone do repo na impressora: `/mnt/UDISK/k2-improvements`
  - Moonraker conf: `/usr/share/moonraker/moonraker.conf`
  - Componentes do Moonraker: `/usr/share/moonraker/components/`
- **NAS Asustor**: `10.10.1.254` — Docker rodando **Spoolman 0.23.1** em `:7912`
- Credenciais SSH: `CLAUDE.local.md` (não versionado)

## Central nativa no Fluidd (dez/2026)

A Central tambem existe dentro do Fluidd: `http://10.10.1.240:4408/#/central` (abas Nivelamento,
Calibracao, DXC2, Diagnostico e Diario). Fonte: fork `opoeta/fluidd`, branch `k2-native` (no PC:
`D:\k2-plus\calibrador\fluidd-k2`). A versao instalada e travada por `TAG`/`SHA` em
`features/fluidd-upstream/install.sh`: publicar = release no fork + atualizar os dois + PR + `k2 update`.
O `calibra.html` continua instalado; correcao de logica precisa valer nos dois.

## ⚠️ ARMADILHA: a página é `calibra.html`, não `nivela.html`

- **Fonte:** `features/nivela_web/calibra.html` → instalado em `/usr/share/fluidd/calibra.html`
- **URL real:** `http://10.10.1.240:4408/calibra.html`
- O `nivela.html` é apenas um **redirect gerado** pelo `install.sh`. Não existe no repo.

## Deploy (sempre este fluxo)

```powershell
git add -A; git commit -m "..."; git push   # + PR e merge no main
ssh root@10.10.1.240 "k2 update"           # reinstala tudo (~2-3 min, impressora parada)
```

O `k2 update` só enxerga o **main** do GitHub (compara `/mnt/UDISK/.k2-version` com o sha do
main). Código só em branch/PR **não chega** — e um `git clean` do update apaga o que foi copiado
na mão. Se o Klipper cair com `Unable to open config file …/custom/<x>.cfg`, a pasta
`/mnt/UDISK/k2-improvements` perdeu uma feature: reinstale ou tire o `[include]` quebrado.

As features rodam como `sh ${SCRIPT_DIR}/features/<nome>/install.sh`. Dentro do `install.sh`,
use `FEAT_DIR=$(dirname "$0")` pra achar arquivos irmãos. Blocos de config no `moonraker.conf`
devem ser **idempotentes** (`grep -q` antes de acrescentar).

## Bugs conhecidos — não tropece

1. **`BOX_INFO_REFRESH` derrubava o Klipper.** Emite internamente
   `BOX_SET_PRE_LOADING ADDR= NUM= ACTION=RUN` com parâmetros **vazios**; dentro do blob
   compilado da Creality (`box_wrapper.cpython-39.so`, sem fonte público) isso vira `None`
   (`NoneType &= int`) e o Klipper cai (`key171` + `key60`). Recupera com `FIRMWARE_RESTART`.
   **→ MITIGADO (jul/2026):** feature `macros/box_guard` intercepta o comando via
   `rename_existing` (ADDR/NUM vazios = no-op logado); a Central pede confirmação no botão
   e mostra "Recuperar (FIRMWARE_RESTART)" se cair. Validado em 24/12/2026: o log mostra `ignorado: ADDR/NUM vazios` e o Klipper segue ready.
2. **O daemon do Docker no NAS cai sozinho** (já caiu 2×). Quando cai, o Spoolman some e o
   Moonraker mostra `spoolman_connected: false`. Comando pra subir em `CLAUDE.local.md`.
3. Containers `prometheus` e `PufferPanel` ficam em restart loop no NAS — fora de escopo.
4. **KAMP com `PROBE_COUNT` menor que o do config derrubava o Klipper.** O probe da K2 é
   blob compilado (`prtouch_v3_wrapper`, fw 1.1.6.1 e 1.1.7.0) e assume SEMPRE a grade do
   `[bed_mesh]` (5×5 = 25 pontos). O `BED_MESH_CALIBRATE` do KAMP adaptava pra 3×3 →
   `IndexError` na linha 1925 → `key60` + shutdown no meio do `START_PRINT ADAPTIVE=1`.
   **→ CORRIGIDO (jul/2026):** `Adaptive_Meshing.cfg` agora é **vendorado** em
   `features/kamp-adaptive-purge/` com o "PATCH K2": área continua adaptativa,
   contagem travada na do config (5×5 parcial foi validado em produção). Nunca voltar
   o download do upstream sem reaplicar o patch.
5. **`BOX_LOAD_MATERIAL TNN=T1A` derruba o Klipper (`key60`, dez/2026, fw 1.1.8.0).** O wrapper do
   `box.cfg` chama `BOX_LOAD_MATERIAL_HEATING/_CUT/_RETRUDE/_EXTRUDE/_FLUSH/_END` **sem repassar o
   TNN** -> `BOX_EXTRUDE_MATERIAL` recebe `None`. **Carregar por comando = `T0`..`T7`** (DXC2,
   `CODEX_CFS_SELECT`, passa o TNN certo; T0=T1A ... T3=T1D, T4=T2A ... T7=T2D). O botao "Carregar"
   do Filament Box da Central chama `T<n>` (+`G28` se nao homed); validado pelo painel. O assistente
   DXC2 (aba Ajustes) tambem: Engate = seletor de slot + "Carregar slot" (`T<n>`), Retracao =
   `DXC2_END_UNLOAD` (zera `attempts` antes: o macro recusa depois de 2 usos sem verificar).
6. **Pos-falha de descarga o CFS fica com estado velho** (`box.filament` preso): o `T0` roda a
   cadeia inteira em silencio e **nao alimenta**. Cura: `FIRMWARE_RESTART` + `G28`, depois `T0`.
   Se o CFS voltar `box.state=disconnect`, espere reconectar (~1 min) antes do `T0`.
7. **Descarga DXC2 (`DXC2_END_UNLOAD`) sobra pedaco no sensor do cabecote** quando o corte nao
   separa: `key865` (nao saiu da conexao) ou `key863` (recuo ok mas sensor ainda ve filamento).
   Tire o pedaco a mao (bico quente, pinca) e confira `filament_detected=False` antes do `T0`.
   Corte validado com `cut_pos_x = -8.00` (era -7.30; janela -9.5..-5.0), gravado no bloco
   SAVE_CONFIG do `printer.cfg` (backup `printer.cfg.bak-20261207-cut`). 2 ciclos
   descarregar+`T0` fecharam sem erro e a purga caiu na calha.
8. **Purga manual:** `X225 Y345` e o ponto de espera (`safe_pos`), **nao** a calha. A calha e
   `X133 Y378` (`extrude_pos`), so alcancavel dentro da janela `M8200` -> purgue sempre pelo macro
   (`T0`), nunca com `G1 E` solto. Extrusao a frio (<170 C) da `key111`.
10. **Anti-gotejamento pos-purga (dez/2026):** `_DXC2_ANTIDRIP` (dxc2.cfg) roda na calha entre o
   FLUSH e o END do `T<n>`: retrai `retract` mm (4.0) e sopra a ventoinha `fan_ms` ms (6000), ajuste ao
   vivo com `SET_GCODE_VARIABLE MACRO=_DXC2_ANTIDRIP VARIABLE=retract VALUE=x` (0 desliga). Reduziu o
   pingado mas nao zerou; suspeita restante = umidade do filamento (CFS 58-62%). Fora de print o `T<n>`
   termina com `M107` (o `BOX_RESTORE_FAN` devolvia a ventoinha de peca em 100%).
9. **Y travou 1x (`key789` "posicao tracking" + `key22`)** durante o 1o `T0` pos-firmware 1.1.8.0;
   com os motores soltos (`M84`) o Y corria livre e o `G28` seguinte passou. Nao reproduziu.

11. **Home depois de reiniciar só o processo do Klipper pode andar ao contrario** (07/12/2026: o
   `G28` apos um `k2 update` empurrou a mesa contra o fundo, `key789` + `key60`; 1 caso, causa
   nao provada, mas `features/motor-state-guard` descreve o mesmo no Y). `no-carto-k2.sh` termina
   com `scripts/mcu_reset.py` (`FIRMWARE_RESTART`) e o SALVAR da Central faz o mesmo apos o
   `SAVE_CONFIG`. `SAVE_CONFIG`/`RESTART` pelo Fluidd ou console **nao** estao cobertos: desligue
   na chave antes do home.

12. **Nao religue o sensor do cabecote durante o print (24/12/2026).** Com o CFS o firmware
   mantem `filament_sensor` desligado (o `master-server.log` mostra `enabled = 1` no boot e
   `enabled = 0` ~20 s depois). Ligado, a descarga do `END_PRINT` acontece com o print ainda em
   `printing` = runout = pausa falsa no fim de todo print de 1 cor. O `LINE_PURGE` ja fez isso por
   cerca de 1 h (PR #95, corrigido no #96); nenhuma impressao rodou nesse intervalo.

## Fatos técnicos que NÃO devem ser redescobertos

- **CFS = objeto Klipper `box`** (+ `filament_rack`), lido pelo Moonraker como qualquer
  temperatura. A **porta 9999 é WebSocket, não HTTP** (curl dá 404) — é por ela que o
  **OrcaSlicer** lê o `boxsInfo` no sync do CFS (espera cor `"#0RRGGBB"`, ignora slot sem
  `type`+`vendor`). `scripts/dump_cfs_9999.py` (roda no PC) captura o payload pra diagnóstico.
- **Precedência de exibição na Central:** rótulo local > RFID > spool vinculado. O rótulo vive
  só no navegador — o Orca lê o RFID direto da impressora e nunca vê o rótulo.
- **Nome/tema do Fluidd:** banco do Moonraker —
  `GET /server/database/item?namespace=fluidd&key=uiSettings.general.instanceName` (nome) e
  `key=uiSettings.theme` (cor primária/claro-escuro). A Central usa os dois.
- **Cor** do CFS vem como `"0RRGGBB"` (prefixo `0`) → normalizar pra `#RRGGBB`.
- **⭐ ESCRITA no CFS ao vivo = comando `set` da porta 9999** (fonte oficial
  `CrealityOfficial/CrealityPrint`): `{"method":"set","params":{"cId":"TNN",
  "filamentsColor":"#FFRRGGBB","filamentType":"PLA","nozzleTempMin":N,"nozzleTempMax":M,
  "cPressureAdvance":P,"cBrandName":marca,"name":nome}}`. Cor em **ARGB** (`#FF`+RRGGBB),
  não o `0RRGGBB` do arquivo. Propaga pra tela/Orca **sem restart e sem 485**. Reler RFID
  de UM slot (seguro): `{"method":"set","params":{"cId":"TNN","cRFIDRefresh":1}}`.
  Já implementado em `k2_cfs_edit.py` (`_envia_9999()` + endpoint `/cfs/rfid`).
- **Materiais:** `000001`=PLA `002001`=PETG `003001`=ABS `004001`=TPU `005001`=ASA
  `006001`=PA `007001`=PC
- **Macros CFS:** `BOX_LOAD_MATERIAL TNN=T1A`, `BOX_QUIT_MATERIAL`, `BOX_INFO_REFRESH`,
  `BOX_EXTRUDE_MATERIAL`. Não há **macro** pra editar material — a edição ao vivo é pelo
  comando `set` da porta 9999 (ver acima); os rótulos locais em `localStorage`
  (chave `cfsrot:{SN}:{TNN}`) continuam mandando na exibição da Central.
- **Luz da câmara:** `output_pin LED`, **`pwm: True`** → `SET_PIN PIN=LED VALUE=0.0..1.0`.
  É **dimerizável** (testado 0/0.25/0.5/1.0, exatos).
- **Firmware da impressora:** lido via **`fw_printenv`** (U-Boot env), não de arquivo.
  É o que o componente `k2_info.py` faz.
- **Spoolman:** a Central fala pelo **proxy do Moonraker** (`POST /server/spoolman/proxy`,
  body `{"request_method":"GET","path":"/v1/spool"}`) pra evitar CORS.
  O `extra.tag` do spool guarda o **TNN** do slot (ex. `"T1A"`) — é assim que slot casa com spool.
- **Probe da K2 = `[prtouch_v3]`** (célula de carga do bico) e **expõe os params padrão de
  sonda**: `samples`/`samples_result`/`sample_retract_dist`/`samples_tolerance` (confirmado
  no dump). Vem `samples: 1`. O calibrador de parafusos pede **3 toques + mediana** via
  runtime no nosso `screws_tilt_adjust.py` (`SAMPLES=`/`SAMPLES_RESULT=`, escopo só da
  medição — **não** liga global, senão o G28/mesh de toda impressão fica 3× mais lento).
- **Sensores:** não chute nomes. Auto-descubra via `GET /printer/objects/list` filtrando
  `extruder`, `heater_bed`, `heater_generic *`, `temperature_fan *`, `temperature_sensor *`.
- **Componentes próprios** (em `features/moonraker-upgrade/`, copiados pelo `install.sh`):
  - `spoolman_admin.py` → `/server/spoolman_admin/config` (GET/POST) e `/scan` (GET)
  - `k2_info.py` → `/server/k2/info` → `{firmware, board, modelo, modelo_cod}`
  - `k2_diario.py` → sem endpoint: grava pausas/erros do print e trocas por slot no banco do
    Moonraker (`namespace=k2_diario`); a aba Diário da Central lê.
  - `k2_resonances.py` → `/server/k2/resonances` (lista os CSVs de
    TEST_RESONANCES/SHAPER_CALIBRATE em `/tmp`) e `/server/k2/resonances/csv?nome=X`
    (colunas + dados) — a Central desenha os gráficos com isso.

## Verificação rápida

```powershell
curl http://10.10.1.240:7125/printer/info                     # estado do Klipper
curl -X POST http://10.10.1.240:7125/printer/firmware_restart # recuperar de shutdown
curl http://10.10.1.240:7125/server/k2/info               # firmware da impressora
curl http://10.10.1.240:7125/server/spoolman/status           # Spoolman conectado?
curl http://10.10.1.240:7125/server/spoolman_admin/scan       # achar Spoolman na rede
```

## Detalhes completos

`docs/K2-HANDOFF.md` — histórico dos commits, estrutura do objeto `box`, schema do Spoolman,
pesquisa do CFS no OrcaSlicer, receitas de curl. **Leia sob demanda.**

## Pendências (nada de código bloqueado — tudo está no ar)

- **Aberto em 24/12/2026 (depende do dono na impressora):** (a) extrudar 100 mm no card 8 e medir
  a sobra (`key846` pausou 2 pecas longas; a roda do CFS mede ~2% menos que o E) antes de mexer em
  `rot_dist`/fluxo; (b) imprimir 1 cor e conferir que termina sem pausa e que a aba Diario registra;
  (c) Spoolman fora do ar (subir o Docker no NAS); (d) testes com peca de
  `docs/REVISAO-FABLE-2026-12-24.md`. CFS 1 estava com 55% de umidade.

- **Mesh x PR Touch — RESOLVIDO (08/12/2026): a sonda mede CERTO, use o mesh a 100%.** A mesa é
  abaulada de verdade (cantos ≈ 0,65 mm abaixo do centro: pilha de folhas medida no paquímetro,
  0,75 mm nos pontos dos parafusos contra 0,10 no centro; a malha previa 0,67–0,73). A conclusão
  de nov/2026 ("exagera 3–6×", `mesh_scale 0.3`) estava **errada** e deixava os cantos com o bico
  até ≈ 0,48 mm alto. Estado validado: `mesh_scale = 1.0`, sem `mesh_trim`, `zoff` PLA 0.075
  (9 quadrados uniformes). **Não reaplicar `mesh_scale < 1` sem prova física nova.**
  `BED_MESH_SCALE` (`features/mesh_scale`) continua existindo, desligado. Para ajuste local de Z,
  imprima uma "escada" (quadrados com Z diferente) e **julgue só depois de descolar** — com as
  peças na mesa a leitura engana. A mesa continua abaulada: peça grande sai com o fundo curvo.

- **Validar ao vivo no 1º `k2 update`:** (a) `box_guard` segura o RELER RFID — o console
  da Central deve logar `BOX_SET_PRE_LOADING ignorado: ADDR/NUM vazios` e o Klipper seguir
  ready; se o boot reclamar do `rename_existing`, remover `[include box_guard.cfg]` de
  `custom/main.cfg`; (b) gráficos de ressonância após um TEST_RESONANCES;
  (c) vínculo Spoolman no editor do slot.
- ~~Validar o `[mmu]` corrigido~~ **[mmu] REMOVIDO (jul/2026)** — decisão do Israel:
  a emulação Happy Hare sobre o blob (3 PRs de conserto em uma semana) foi substituída
  pelo **Filament Box da Central** (dados 100% stock) + **sync nativo do Orca pela porta
  9999** (fork Jacob/mainline — não precisa mais do objeto `mmu`). O `install.sh` da
  feature `macros/orca-filament-sync` virou **desinstalador idempotente** (remove
  `klippy/extras/mmu.py`, `custom/mmu.cfg` e o include no próximo `k2 update`).
  Código antigo vive no histórico do git (até PR #35).
- **Testar o "Teste do papel"** (novo, no card Nivelamento dos parafusos): move o bico pra
  cima de cada parafuso a Z=0,10 mm usando as coordenadas do `[screws_tilt_adjust]`; limpa o
  mesh no início (`BED_MESH_CLEAR`). FRENTE ESQUERDO é a referência. **Se "não aparecer":
  é cache do navegador — Ctrl+F5** (o arquivo é copiado pelo install da nivela_web).
- **CFS = painel "Filament Box" da Central (jul/2026, substituiu o painel MMU):**
  reimplementação stock do widget do Jacob10383 no `calibra.html` — status + **temp/umidade
  do CFS** (`box.T1.temperature`/`dry_and_humidity`), bico com/sem filamento
  (`filament_switch_sensor filament_sensor`), grade de slots com **heurística
  anti-fantasma** (presença = `vender` OU `remain_len` válidos; nunca cor/material, que são
  RFID "latcheados"), peso restante via Spoolman (`extra.tag` = TNN), **cadeia de runout
  calculada no cliente** (mesmo tipo+cor; o firmware faz a troca se `auto_refill=1`),
  Load (`BOX_LOAD_MATERIAL` com confirm + guarda) / Unload (`BOX_QUIT_MATERIAL`), RFID por
  slot (`/server/k2/cfs/rfid`) e **editor ao vivo** (`POST /server/k2/cfs/edit` →
  porta 9999, sem restart). Encoder/buffer/clog do widget do Jacob **não existem no stock**
  (plugin fechado) — omitidos de propósito. `box.filament` é índice de seleção *stale*:
  "Loaded" só quando o sensor do printhead confirma.
- **CFS ao vivo pela porta 9999 (out/2026):** a Central abre `ws://IP:9999` **só leitura**
  (`get boxsInfo/ReqPrinterPara` + `ok` no `heart_beat`; **nunca** `set`). `materials[].state`
  (0 vazio · 1 manual · 2 RFID · 3 alimentando · 4 retraindo) e `selected` mandam na presença
  quando frescos (<12 s); senão cai na heurística do objeto `box`. `feedState` vira a faixa
  "CFS T1B: purgando" no topo e `err.key≠0` a faixa de erro (836/839 = entupimento CFS→sensor).
  Protocolo do CFSail (military-cat/Mainsail-CFS-Panel, GPL-3.0).
- **Sync do Orca sem o `[mmu]`:** o caminho é o **CFS nativo pela porta 9999** (build do
  fork Jacob / mainline com CFS — HANDOFF §9). No Orca: impressora conectada via IP →
  sync de filamento lê o `boxsInfo` direto. O Filament Sync via "Printer Agent = Moonraker"
  (Happy Hare) **deixou de existir** junto com o `[mmu]`.
- **Testar a "Calibração pelo papel"** (base DnG-Crafts/K2-Leveling, card Nivelamento):
  "Iniciar (60°C + bico 205°C)" → aquece os dois e **espera o BICO** (M104/M109) → home com
  o bico quente (na K2 o probe é a célula de carga do bico; homear frio e medir quente dá Z
  errado) → espera a mesa (M190) → `SET_GCODE_OFFSET Z=0 MOVE=0` + `BED_MESH_CLEAR` → leva o
  bico a **Z=0,1 mm** no **Centro** (referência) e em cada canto (coords do
  `[screws_tilt_adjust]`; centro do `axis_min/max`). Folha presa=APERTA (horário),
  solta=SOLTA. "Subir 5mm" pra trocar o papel; "Encerrar" = sobe + `G28` + `TURN_OFF_HEATERS`.
  **Se "não aparecer": Ctrl+F5** (cache). Obs.: o offset fica zerado (transitório; reseta no
  restart) — re-grave seu Z-offset e crie o mesh de novo depois. Implementado na web de
  propósito (o `bl_macros.cfg` do DnG some em firmware update → erro XS3002).
- **Z-offset tem DOIS níveis (jul/2026 — causa do "offset zera quando reinicia").**
  O ajuste fino da Central usa `SET_GCODE_OFFSET` (gcode offset): **transitório** —
  zera em restart E o `START_PRINT` o **re-seta a cada print** (`offset_<material>
  + offset_placa_<placa>`, todos 0 por padrão). Persistência: (a) **por
  placa+material** (recomendado) — Central grava `zoff_<material>_<placa>` via
  `SAVE_VARIABLE` (`[save_variables]` → `k2_vars.cfg`, instalado pelo
  start_print/install.sh com guarda anti-duplicata) e o `START_PRINT` dá
  **prioridade** a esse valor sobre a soma legada; "Limpar" grava `None` (o if
  ignora); ou (b) global — `Z_OFFSET_APPLY_PROBE` + `SAVE_CONFIG` (funde no
  probe). **Nunca os dois pra mesma correção** (aplicaria em dobro).
- **Placas são auto-registradas (jul/2026).** `<placa>` agora é o **nome real**
  da placa do slicer "slugado" (`Textured PEI Plate` → `textured_pei_plate`), não
  mais o binário. Na 1ª impressão de cada placa o `START_PRINT` grava
  `placa_<slug> = "<nome real>"` no `k2_vars.cfg` (**grava-só-na-mudança**, pra
  poupar flash) e a Central **monta o dropdown de placas sozinha** lendo os
  `placa_*`. Cada placa física vira um offset próprio, sem hardcode. Mantém
  `PLACA_BIN` (textured/smooth) **só** pra soma legada `offset_placa_*` e como
  **fallback de compat** dos `zoff_*` binários salvos antes desta versão. O nome
  é sanitizado no Jinja (só `[a-z0-9 -]`) — evita `;`/`#`/`*` que o parser corta.
- **Pressure Advance persistente por material (jul/2026).** Mesma mecânica do
  Z-offset: a Central grava `pa_<material>` no `k2_vars.cfg` e o `START_PRINT`
  reaplica `SET_PRESSURE_ADVANCE` a cada print (é transitório, zera no restart).
  Cadeia: material exato → material-BASE (PLA-CF cai em `pa_pla`) → `pa_default`.
  Só aplica se houver valor salvo; senão deixa o default do slicer. **PA medido pela célula de carga
  (dez/2026, card 7 "Medir PA"):** `READ_PRES C=3840` (stock, 3 s) lê a força no bico enquanto
  extruda; o PA só age em movimento com X/Y, então vai e vem X133–141 na calha; o valor sai do
  degrau de DESCIDA do fluxo. Validado com Hyper PLA 220 C: sensor 0,052, peça 0,045–0,055.
  Cálculo testado em `features/nivela_web/dev-mock/test_pa.js`. Não gravado sozinho.
- **Parafusos — convenção FECHADA com fonte (pesquisa jul/2026).** Klipper
  `Config_Reference`, `screw_thread: CW-M4`: *"A clockwise rotation of the knob
  **decreases the gap** between the nozzle and the bed"* → **horário = mesa SOBE**,
  visto **de cima**, "através da mesa" (Klipper **PR #4658**: por baixo o giro aparente
  inverte — foi a causa do flip-flop dos testes físicos). Teste físico do Israel
  confirmou. Creality (manual + wiki) e DnG-Crafts **não documentam** sentido nenhum.
  - **A estrela do card é o EFEITO medido pelo probe** (`SUBIR`/`DESCER`), inequívoco:
    `sign=CW` = canto abaixo da base → **SUBIR**; `sign=CCW` = acima → **DESCER**
    (`_acao_pt` no py e `const sobe = d.sign === "CW"` no html). **Nunca inverte.**
  - A dica de sentido é **`const horario = sobe`** (CW-M4: horário diminui o gap).
    Se um teste físico contradisser de novo, é **ângulo de visão** — a resposta é o
    "se piorar, inverta" do card, **não** flipar o código.
- **Medição dos parafusos "mudava sozinha" a cada rodada (jul/2026) — causas achadas:**
  (1) o wrapper `SCREWS_TILT_CALCULATE` rodava `Z_TILT_ADJUST` antes de **cada** medição
  e os fusos motorizados re-convergiam diferente a cada rodada; (2) medição com **bico
  frio** — o probe É a célula de carga do bico e o firmware só proba a 140°C; (3) 1
  amostra por ponto (ruído da célula); (4) **bug**: o `_RELATORIO_PARAFUSOS` do console
  ainda tinha a convenção invertida (contradizia os cards). **Protocolo atual:** wrapper
  aceita `TILT=0` (mede sem re-alinhar fusos); `NIVELA_PARAFUSOS` aquece **bico 140°C**
  (`NOZ_TEMP`) + mesa e só mede quente; a Central faz **MEDIR robusto** (2 passes,
  desempate se divergir >0,03mm, mediana + repetibilidade no card) e **Re-medir (1
  passe, TILT=0)** pro loop girar-knob→conferir. Folha térmica: nivelamento manual da
  Central usa bico a **140°C** (marca a folha térmica de 0,10mm no contato, sem ooze).
- **Testar** o botão "Sincronizar com Spoolman" (vai criar 2 filaments novos — é esperado, veja o
  HANDOFF §5).

## Referências externas (memória — de onde puxar quando chegar a hora)

Repos de terceiros que **não** copiamos inteiros, mas são a fonte de referência
para tarefas específicas. Avaliados em out/2026. **Lista mestra completa (o que já
trouxemos, o que falta, riscos): [`docs/REFERENCIAS-EXTERNAS.md`](docs/REFERENCIAS-EXTERNAS.md)
— atualize-a a cada repo novo avaliado.**

**Handoff da sessão de calibração (out/2026)** — problemas abertos, lições operacionais e
regras para operar a impressora por SSH: [`docs/HANDOFF-SESSAO-2026-10.md`](docs/HANDOFF-SESSAO-2026-10.md)

- **Cartographer → `Rcpilot33/k2-improvements`.** Quando o usuário for instalar o
  Cartographer ou falar de Cartographer, **as referências vêm daqui.** É outro fork
  (base Jacob10383) focado em **instalador guiado + caminhos de Cartographer V3/V4**
  (mount offset, migração do probe stock, recuperação DFU). Validado até firmware
  1.1.5.5. Os *macros* dele (START_PRINT, M191, bed mesh com soak, overrides) não
  têm nada além do que já temos — o valor é o **instalador/Cartographer**.
- **DXC2 + Beacon → `Tinman-FP/Creality-K2-Plus-DXC2-Beacon`.** Tarefa FUTURA pedida
  pelo usuário: **ferramentas de ativação e calibração do DXC2 na Central (calibra.html).**
  DXC2 = extrusor **dual-drive** (Phaetus/D3vil) com guilhotina, 1 bico, multicolor via
  troca, trabalha junto com a CFS. Beacon = sonda eddy-current (substitui o probe de
  célula de carga; precisa do binário USB-bridge armv7l). Pinado no firmware 1.1.6.1
  (1.1.7.0 em uso; Beacon não testado aqui). Os comandos/macros ficam em `config/macros/*.cfg`
  e `docs/DXC2-CFS.md`/`docs/BEACON.md` — **ler esses arquivos** para extrair os nomes
  reais antes de ligar botão. Calibração exige **medição física** (offset X/Y do Beacon,
  bico↔probe, alinhamento da guilhotina) e pode causar colisão → toda ferramenta web
  com `confirm()` + guarda de impressão, como já fazemos no painel do CFS.
- **Firmware aberta / auto-PA → `Jacob10383/k2-plus-custom-firmware`.** Firmware
  alternativa completa (Kalico) com `prtouch.py` e `box_*.py` **abertos**. Só interessa
  se um dia for atacar auto-PA por fora do stock. **`TEST_APAX`/`AUTO_APAX` do stock foram
  testados e não fazem nada útil** (só esfriam o bico) — removidos da Central. Via
  preferida p/ PA automático agora: **câmera do bico + visão computacional**
  (`undingen/PressureAdvanceCamera`, ver a lista mestra).
