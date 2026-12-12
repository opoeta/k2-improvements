# Auditoria 12/12/2026 — START_PRINT e demais lógicas

Feita por agente Fable, só leitura (sem SSH, sem gcode na impressora). A seção "Validar PA" do
calibra.html ficou de fora. Testes locais existentes passaram. Arquivos instalados conferidos
(start_print, dxc2, Adaptive_Meshing, overrides, bed_mesh) são iguais aos do repo.

"Confirmada" = leitura de código, teste local ou GET no Moonraker. Nada foi executado na impressora.
Os itens 1, 2, 6 e 7 foram reconferidos por busca no código.

## Correções (12/12/2026, branch `fix/auditoria-1212`)

Itens 1 a 15 corrigidos, com testes locais passando. **Nada instalado na impressora nem validado em
print real.** Exceção no item 15: o `G28 Z` repetido (SP9) ficou como está (só economiza ~40 s e
mexe no homing sem poder testar).

- Falta provar na impressora: mesh com a torre de purga (1), mesa de volta ao alvo depois do `M191`
  (2), guarda de print e reset no `k2 update` (3), botões da barra de 1a camada só liberando depois
  da primeira extrusão (8).
- Testes novos: `features/moonraker-upgrade/test_guardas.py`,
  `features/nivela_web/dev-mock/test_guardas.js`.

## Segunda rodada (12/12/2026, branch `fix/auditoria-resto`)

Aplicados: SP9 (`G28 Z` repetido), os itens abertos de 08/12 (SP3, SP8, Z3, Z7, A5, A7, A8, A9,
A10, A11, A13, A14) e as 8 melhorias. Z6 entra na linha de estado da 1a camada.

Comportamento novo a saber:
- Soak: so com mesa fria na chamada; `soak_min` (Central) ou 5 min com mesa >= 80 C. `SOAK_TIME`
  do fatiador continua mandando.
- Rodizio de backups move os antigos para `backups-antigos/` (nada e apagado).
- Download so com certificado TLS valido (testado na impressora) e K2-Camera em commit fixo.

Testes locais passando. Falta prova em print real: soak, `G28 Z` pulado, assistente de Z-offset,
"conferir o mesh" da folha, restaurar `k2_vars.cfg`.

## Falhas (mais grave primeiro)

| # | Onde | O que acontece | Situação | Correção mínima |
|---|---|---|---|---|
| 1 | `features/kamp-adaptive-purge/Adaptive_Meshing.cfg:21` | Mesh adaptativo ignora a torre de purga; torre longe da peça fica fora da malha (bico estimado ~0,38 mm alto) | Confirmada, sem print de prova | Somar `printer.prime_tower.polygon` aos pontos quando a torre for detectada e não houver perfil em cache |
| 2 | `features/macros/m191/m191.cfg:25-31` + `start_print.cfg:136-139` | Câmara > 40 C com mesa <= 99 C: mesa fica em 105 C o print todo, `fan2` em 60% | Mesa: confirmada; fan2: suspeita | `M140 S{BED_TEMP}` e `M106 P2 S0` depois do `M191` |
| 3 | `k2`, `bootstrap-k2.sh`, `no-carto-k2.sh:15,94-96`, `scripts/mcu_reset.py` | `k2 update` roda com print em curso e o mata; falha no meio pula o FIRMWARE_RESTART final | Confirmada | Abortar se printing/paused; `trap EXIT` com o mcu_reset |
| 4 | `k2_features.py:216-227`, `calibra.html:2680-2698` | Ligar/desligar recurso reinicia só o processo do Klipper (home pode andar ao contrário); servidor não checa impressão | Confirmada | `resetaMotores()` após ready; recusar em printing/paused |
| 5 | `bootstrap-k2.sh:63` | Apaga o repo antes de extrair; tarball truncado deixa o Klipper sem cfgs | Confirmada | Apagar só depois do `tar` |
| 6 | `calibra.html:5130-5147` | Botão FIRMWARE_RESTART da barra fixa sem confirmação: um toque mata o print | Confirmada | `confirm()` quando imprimindo |
| 7 | `calibra.html:525` | Botão "Recuperar (FIRMWARE_RESTART)" não tem handler (sumiu no commit 664f91d) | Confirmada | `$("recuperar").onclick = () => $("fwrestart").click();` |
| 8 | `calibra.html:4085-4133` | Barra de 1a camada ativa durante o START_PRINT: SALVAR grava offset velho na combinação nova | Confirmada; em pausa: suspeita | Liberar só com `filament_used > 0` e state `printing` |
| 9 | `k2_dxc2.py:190-206`, `calibra.html:2451-2464` | Chaves do DXC2 sem min/max: `-95` em vez de `-9.5` vai para o box.cfg | Falta de validação confirmada; dano: suspeita | Tabela min/max no servidor e na Central |
| 10 | `spoolman_admin.py:69-104`, `k2_cfs_edit.py` | Regex sem âncora (quebra de linha grava seções no moonraker.conf); escrita não atômica; `/scan` aceita subnet livre; socket bloqueante | Confirmada | `re.fullmatch`, temp + `os.replace`, fixar subnet/portas, `run_in_executor` |
| 11 | `calibra.html:1469-1487` | Timeout/queda de Wi-Fi libera os botões com comando ainda rodando; `/key3/` casa key30..key399 e reenvia | Confirmada | `esperaOciosa()` no catch; `key3\b` |
| 12 | `start_print.cfg:126-127` | Mesa mais quente que o alvo: espera muda; `BED_TEMP=0` trava até cancelar | Confirmada | `{% if BED_TEMP > 0 %}` e mensagem de esfriando |
| 13 | `start_print.cfg:201,235-237`, `calibra.html:3482` | SAVE_CONFIG depois de print adaptativo persiste mesh parcial como `default` | Estado confirmado; persistência não executada | `confirm()` no SALVAR quando o default não cobre a mesa |
| 14 | `calibra.html:2043-2045` | "Descarregar" do Filament Box manda `BOX_QUIT_MATERIAL` cru com DXC2 | Suspeita | Usar `DXC_UNLOAD` quando DXC2 ativo |
| 15 | `start_print.cfg:24,40,126-285` | Apóstrofo em PLATE aborta; ABS-GF/ASA-CF sem heat bump; `°C` em MSG; `G28 Z` repetido | Confirmada | Sanitizar, casar por prefixo, tirar acentos |

## Auditoria de 08/12

- Fechados: SP1, SP2, SP4/SP5, SP6, A1, Z2, A9 (resta 1 caso no "Teste do papel": centro feito + Iniciar de novo).
- Abertos, na tabela acima: SP7, SP9, SP10, Z1/Z4/Z5, A3, A4, A6, A12.
- Abertos, fora da tabela: SP3, SP8, Z3, Z7, A5, A7, A8, A10, A11, A14.

## Melhorias

| # | O quê | Esforço |
|---|---|---|
| 1 | Teste Jinja do wrapper KAMP com torre | 30 min |
| 2 | Assistente de Z-offset com a mesma preparação do START_PRINT | 2-3 h |
| 3 | Aviso quando não existe `zoff_<mat>_<placa>` | 15 min |
| 4 | Um reinício só por `k2 update` | 1-2 h |
| 5 | Soak padrão com mesa >= 80 C | 15 min |
| 6 | `klipperOk` sem depender de `ocupado`; `dxcRestart` esperar 4 s | 15 min |
| 7 | Rodízio de backups (`printer-*.cfg`, `box.cfg.bak.*`) | 30 min |
| 8 | `cors_domains` com o IP lido em vez de fixo | 10 min |

## Não olhado

- `calibra.html`: Filament Box/Spoolman (render), WS 9999 e conferência arquivo x CFS, início do
  Nivelamento Perfeito, mesh 3D/ressonância, sensores/tema/abas, HTML/CSS, XSS por `innerHTML`.
- Features: cartographer, entware, fluidd, axis_twist_compensation, probe-speed,
  save-config-restart, virtual-sdcard-guard, prtouch_safe_xy, screws_tilt_adjust, dev-mock.
- Blobs da Creality (prtouch_v3, box_wrapper).
