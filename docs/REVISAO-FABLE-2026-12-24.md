# Revisão Fable — 1ª camada e atolamentos na troca (24/12/2026)

- Código revisado: `origin/main` `c34d237` (= `/mnt/UDISK/.k2-version` da impressora), checkout `D:\k2-plus\calibrador\wt-revisao`.
- Impressora `10.10.1.240`, firmware 1.1.8.0, **somente leitura** (logs, arquivos, GET). Nada foi alterado nela nem no repo.
- Método: evidência da impressora primeiro, código depois. Cada causa vem marcada **CONFIRMADA**, **PROVÁVEL** ou **HIPÓTESE**.
- Horários no fuso da impressora (-03). Relógio conferido: `Thu Dec 24 11:03:45 -03 2026`, correto.

## 0. Resumo

1. **Não há falha registrada depois de 18/12.** Último job: `scarf3_1.gcode`, 18/12 19:04–19:38, concluído. A impressora está ligada desde 21/12 ~15:24 e não imprimiu nem aqueceu. O `k2 update` para `c34d237` rodou em 18/12 21:15–21:18, **depois** do último print: **o código instalado nunca imprimiu**.
2. **Atolamento de troca de cor (corte / recuo / carga): nenhum registro desde 07/12**, dia em que o corte foi ajustado. Única impressão multicolor na janela de logs: 14/12 10:23–12:13, 10 trocas, todas limpas. Amostra pequena.
3. O que **parou impressão** na janela foi outra coisa: `key846` ("box speed is smaller than extruder") em 13/12 14:25 e 14/12 03:26, no meio de peça longa de **1 cor**. Causa provável: a roda do CFS mede 2,0–2,2% menos filamento do que o extrusor recebe de comando; a diferença acumula e o firmware pausa com ~1,2–1,3 m de diferença (55–66 m de print).
4. **1ª camada: nenhuma falha em log desde 08/12.** Defeito de qualidade em peça concluída não deixa rastro. Achados de mecanismo: peça ≤ 150 mm imprime sem soak com a mesa ainda subindo; a malha envelhece quando a carga inicial falha; o erro centro × borda do doc de 13/12 segue sem o teste T0.
5. O conserto do G-code de troca que desliga o sensor do cabeçote ("recuo vira fim de filamento e pausa") existe **só no perfil do Orca do PC**. Não está em nenhum ramo do git nem no gerador da Central.

## 1. O que a impressora registrou

### Fontes e retenção

| Fonte | Cobre | Observação |
|---|---|---|
| `/mnt/UDISK/creality/userdata/log/master-server.log*` (10 arquivos, 60 MB) | 11/12 23:52 → 24/12 | Melhor fonte: respostas do Klipper, roda do CFS a cada ~3 s, pontos da malha |
| `/mnt/UDISK/printer_data/logs/klippy.log*` | 19/12 → 24/12 | ~176 MB/dia, 5 rotações. **Nenhuma falha de dezembro sobrou no klippy.log** |
| `fault_code_info.json` | 23/11 → 18/12, 76 falhas | Só código, hora e valores |
| `print_history_record.json` + histórico do Moonraker | 24/11 → 18/12, 50 jobs | |
| `delay_image/video/*.mp4` | 23 time-lapses, último 14/12 08:37 | Câmera rasante, 1080p: mostra a peça, não mostra esmagamento |

### Linha do tempo (só o que falhou ou serve de prova)

| Quando | O que | Tipo |
|---|---|---|
| 06/12 | `key835`, `key836`, `key839`, `key849` [1,A], `key60` em `BOX_EXTRUDE_MATERIAL`, `key789` y | Instalação do DXC2 |
| 07/12 12:09–15:54 | `key864`, `key836` [2,A] ×3, `key849` [2,A], `key863`, `key865`, `key852`, código 528 | Ajuste do corte (`cut_pos_x` -7,30 → -8,00). **Último erro de troca registrado** |
| 08/12 16:08 | `teste_1a_camada_9quadrados_T4` parou aos 9 min | Pausa da IA (código 101), falso positivo já conhecido |
| 10/12 12:13 e 12:55 | `key839` [1,"C"] ×2 em `Maleta_Gi_plate_1` (1 cor) | Sem log do dia |
| 12/12 17:33:17 | `key831` [2] no fim do Cubo → `key111` 17:34:16 → job "error" 17:38:25 | Falha na descarga do END_PRINT |
| 12/12 18:10:27 e 18:52:58 | `key844` na carga inicial; carga OK 18:53 | 1ª camada saiu com malha de 45–96 min |
| 13/12 14:25:26 | `key846`, camada 113, 65,7 m | Pausa no meio da peça |
| 13/12 16:12:41 → 17:36 | `key16`, `key111` ×3, "SET M109 S0" | Retomada falhou, cancelado |
| 14/12 03:26:32 | `key846`, camada 64, ~54,4 m | Pausa de 3 h 32. Retomada única 06:58:09, concluiu 08:37 |
| 14/12 10:23–12:13 | Multicolor, 10 trocas (purgas 101–306 mm) | Todas limpas |
| 18/12 19:04–19:38 | `scarf3_1.gcode` | Concluído. 21:15 `k2 update` |

- Jobs encerrados nos primeiros minutos desde 08/12: só `vfa_job` (09/12 22:39) e `validar_pa_t1c` (11/12 20:20), os dois com 0 mm extrudado. **Nenhum cancelamento de 1ª camada em log.**
- `key798` 'e' em todo reinício do Klipper (12/12 15:45 e 23:04, 13/12 17:50 e 20:31, 18/12 21:17): conhecido.

## 2. Achados, por impacto

### A1 — `key846` pausa peça longa de 1 cor a cada ~55–66 m

- **Severidade:** ALTA. **Área:** troca de filamento / alimentação.
- **Evidência:**
  - 13/12 14:25:26 `!! key846 empty printing, box speed is smaller than extruder`, slot T1A, 65.736 mm extrudados, 4 h 08 depois da purga inicial (10:17).
  - 14/12 03:26:32, mesma mensagem, T1A, ~54.400 mm, 3 h 19 depois da purga inicial (00:07).
  - Nos dois casos a roda do CFS (`boxParam ... measuring_wheel`) andava normal até o erro: 14/12 03:23:30 → 03:26:30 = 727 mm em 180 s; 13/12, últimos 84 s = 243,6 mm de roda para ~202 mm de E. Não é enrosco, não é fim de carretel.
  - Roda ÷ E comandado, sempre abaixo de 1: 13/12 **0,9806** (51,9 m, 46 amostras); 14/12 **0,9778** (62,9 m, 59 amostras); T1D em 14/12 0,9746 (4,7 m). Sem tendência com a velocidade (2,7–6,0 mm/s de filamento; terços lento / médio / rápido: 0,976 / 0,982 / 0,980 em 13/12 e 0,989 / 0,971 / 0,977 em 14/12). Parece erro de escala, não patinagem que cresce com a vazão.
  - Diferença acumulada estimada no disparo: 13/12 ≈ 1,27 m; 14/12 ≈ 1,21 m. Os comprimentos diferem 21% e os tempos 25%; a diferença acumulada, 5%.
  - Depois da retomada de 14/12 (07:01 → 08:33): mais 21,2 m, diferença 0,49 m, sem novo erro. O contador zera na pausa ou na retomada.
  - Strings do blob `box_wrapper.cpython-39.so`: `check_printing_used_material`, `current_measuring_wheel`, `diff_length`, `SPEED_ERR` (≠ `ENWIND_ERR` / `key847`, que é enrosco). O detector do master-server (`EmptyPrintDetect.c`, código 528) marcava `isemptyprint: 0` em 13/12: não foi ele.
  - `printer.cfg`: `[extruder] rotation_distance: 6.9` (fábrica). `k2_vars.cfg` sem `rot_dist`. O "rotation_distance está certo (100 mm → sobrou 20,0)" do `HANDOFF-SESSAO-2026-10.md` foi medido em outubro, com o extrusor **stock**, antes do DXC2 (06/12).
- **Causa:**
  - **PROVÁVEL:** o firmware compara E comandado com a roda do CFS; com 2% de diferença constante, dispara `SPEED_ERR`.
  - **HIPÓTESE (2 casos):** o critério é diferença acumulada ≈ 1,2–1,3 m desde a última carga/retomada.
  - **Não determinado:** se é o DXC2 que empurra 2% a menos ou a roda que lê 2% a menos. Pelo filamento ser o mesmo nos dois sensores (o buffer só guarda centímetros), uma das duas escalas está errada.
  - **Contra-exemplo possível:** `Maleta_Gi_plate_1` (10/12, ~125 m pelo Moonraker, 43,8 m pelo registro da Creality) não teve `key846`. Sem log do dia; pausas (IA 13:46, `key839` 12:13/12:55) podem ter zerado o contador.
- **Conserto mínimo (sem código novo):**
  1. Medir o extrusor na Central, card 8 "Extrusora & fluxo" (marca a 120 mm, extruda 100 mm, mede a sobra). Esperado se for o DXC2: entra ~97,8 mm.
  2. Se confirmar: "Aplicar e salvar" (`rot_dist` ≈ 6,9 × 0,978 ≈ **6,75**; `_K2_ROT_APLICA` reaplica em todo boot e print). Depois **baixar o fluxo do filamento no Orca na mesma proporção** (0,96 → ~0,94) ou refazer a calibração de fluxo, e reconferir o zoff: o fluxo de 0,96 foi calibrado em 09/12 já com o erro embutido.
  3. Se a régua der 100 ± 0,5: o erro é da roda. O mesmo par (`rot_dist` 6,75 + fluxo −2%) ainda casa E com a roda sem mudar o plástico depositado. Decisão do dono.
  - Não existe chave no `box.cfg` para o limiar do `key846`.
- **Validação física:** peça de 1 cor > 70 m (≥ 210 g) num slot só, sem pausa. Passa se não der `key846`. Durante o print, `GET /printer/objects/query?box&print_stats`: (`filament_used` − variação de `box.T1.measuring_wheel`) deve ficar abaixo de ~0,3 m em 70 m.
- **Enquanto não medir:** em peça > 50 m de uma cor, esperar 1 pausa `key846` e tocar **Continuar uma vez só** (ver A7).

### A2 — Peça ≤ 150 mm: malha e 1ª camada com a mesa ainda subindo

- **Severidade:** ALTA. **Área:** 1ª camada.
- **Evidência:**
  - `start_print.cfg:191`: `PRECISA = soak_grande_min (20) se LADO > 250; soak_medio_min (10) se > 150; senão 0`.
  - Log: `Soak pelo tamanho: peca 138 mm pede 0 min - mesa quente ha 0 min` em 13/12 20:39:33, 13/12 22:15:24 e 18/12 19:08:43. Em 13/12 20:39 a malha começou 42 s depois (20:40:15).
  - Em toda partida da janela a mesa estava "quente ha 0 min" (9 de 9).
  - Deriva medida em 12/12 22:17 → 23:02 (8 pontos, sem refazer o zero): ponto mais alto +0,018 aos 9 min, +0,027 aos 12, +0,040 aos 21, +0,055 aos 45; amplitude da forma 0,302 → 0,330. O comentário de `start_print.cfg:172` diz o mesmo ("faltam 0,05 mm aos 3 min, 0,02 aos 18").
  - Entre o fim da malha e o primeiro cordão na peça passam ~3 min (carga do CFS + purga de 270 mm + LINE_PURGE).
- **Causa — PROVÁVEL:** peça pequena tira o zero e a malha quando a mesa acabou de bater 50 °C; a mesa sobe 0,02–0,03 mm durante a 1ª camada. Peça grande espera 10–20 min e vê menos. O mesmo `zoff_pla_high_temp_plate = 0,055` dá esmagamento diferente por classe de tamanho, da ordem da janela estimada no doc de 13/12 (±0,021).
- **Conserto mínimo:** `start_print.cfg`, 2 linhas.
  ```
  variable_soak_pequeno_min: 5
  ...
  {% set PRECISA = CFG.soak_grande_min if LADO > 250 else (CFG.soak_medio_min if LADO > 150 else CFG.soak_pequeno_min) %}
  ```
  Custo: +5 min por peça pequena com mesa fria. Sem código: aquecer a mesa 10–15 min antes de mandar a peça pequena, ou `soak_min` fixo na Central (mas ele substitui a regra por tamanho: peça grande passaria a esperar só esse valor).
- **Validação física:** a mesma peça pequena de 1 camada duas vezes, no mesmo ponto da mesa: (a) mesa fria, (b) mesa pré-aquecida 15 min. Fotografar a face de baixo e medir a espessura no centro. Diferença ≥ 0,02 mm confirma.

### A3 — A malha envelhece quando a carga inicial falha (sem guarda de idade)

- **Severidade:** ALTA quando acontece. **Área:** 1ª camada.
- **Evidência:** 12/12: malha 18:08:31 → `key844` 18:10:27 e 18:52:58 → 1ª camada de 18:54 a 19:45, com malha de 45–96 min e a mesa ~0,05 mm mais alta. Resultado: ondas (foto no doc de 13/12, causa C3). A ordem é `START_PRINT` (malha) → `T<n>` do fatiador (carga + purga): qualquer erro de carga envelhece a malha. A guarda proposta em `PRIMEIRA-CAMADA-2026-12-13.md` (`_K2_MALHA`, idade > 10 min) **não foi implementada** (sem ocorrência em `start_print.cfg`).
- **Causa — CONFIRMADA** (1 caso com foto). 
- **Conserto mínimo:** a guarda do doc de 13/12: gravar o instante do fim da malha e, no primeiro macro depois da carga (o `_BOX_PURGE_ON_CHANGE` já roda ali), avisar com `RESPOND TYPE=error` se passou de 10 min. Só avisa; refazer a malha sozinho fica para depois.
- **Sem código:** se a carga inicial falhar e a parada passar de ~10 min, cancelar e recomeçar.
- **Validação física:** provocar pausa de 15 min na carga inicial; o aviso tem de aparecer no console.

### A4 — Erro relativo de Z centro × periferia (C1 de 13/12): segue aberto

- **Severidade:** MÉDIA–ALTA em peça > 250 mm. **Área:** 1ª camada.
- **Situação:** os testes T0–T3 do doc de 13/12 não têm resultado em lugar nenhum (nem o Cubo das 06:16 de 13/12 com zoff 0,055). Sem a espessura medida da chapa de 1 camada não dá para separar grade 5×5, viés da sonda na borda e mesa mudando de forma.
- **Dado novo desta revisão:**
  - Z_TILT converge em 0–2 tentativas (faixa final 0,002–0,015): descartado de novo.
  - Centro logo após o `G28 Z` em 14 partidas: −0,0165 a +0,0225. Três toques no mesmo ponto: ±0,005. Ruído da sonda continua pequeno.
  - Multicolor de 14/12 (`brim` 8 mm, ventoinha desligada nas 3 primeiras camadas) e 18/12 concluíram sem pausa; a malha cobriu aba, saia e torre (limites (43,99; 13,37)–(306,01; 345,0) em 14/12): item 1 da auditoria de 12/12 validado em print real.
- **Causa:** sem mudança — existe (ALTA), origem não separada (MÉDIA).
- **Conserto mínimo:** nenhum antes do T0. **Não mexer em `mesh_scale` nem em `first_layer_flow_ratio`.**
- **Validação física:** T0 do doc de 13/12 (espessura em 13 pontos da chapa do `Cubo.gcode`). Fazer **depois** de resolver o A1: mudar `rot_dist`/fluxo muda o esmagamento.

### A5 — Conserto do sensor na troca só existe no Orca do PC

- **Severidade:** MÉDIA (volta a pausar em toda troca se o perfil for refeito). **Área:** troca de filamento.
- **Evidência:** G-code impresso em 14/12 (`Maleta_Grande_12_Viais_plate_3.gcode`), bloco de troca:
  ```
  ; SENSOR (bug real, dez/2026): com o sensor do cabecote ligado, o recuo da troca vira
  ; "fim de filamento" e pausa a impressao. Desliga na troca e NAO religa (...)
  SET_FILAMENT_SENSOR SENSOR=filament_sensor ENABLE=0
  M8200 P S4
  ```
  Esse trecho não existe em `features/kamp-adaptive-purge/slicer-templates/orca-change-filament.gcode`, nem em `calibra.html` (gerador dos templates), nem em nenhum ramo (`git log --all -S"NAO religa"` vazio).
- **Causa — CONFIRMADA** (divergência repo × perfil em uso). Efeito colateral do conserto em uso: depois da 1ª troca o sensor do cabeçote fica sem `pause_on_runout` até o fim do print; o fim de carretel passa a depender só do CFS (em 14/12 11:12:51 o remapeamento `T1A -> T1D` funcionou por esse caminho).
- **Conserto mínimo:** copiar as 4 linhas do perfil do Orca para o template do repo e para o gerador da Central (linha depois do `M106 S255`).
- **Validação física:** gerar o perfil pela Central num Orca limpo e imprimir 3 trocas sem pausa falsa.

### A6 — Troca em print de arquivo não passa pelas proteções do DXC2

- **Severidade:** MÉDIA (latente). **Área:** troca de filamento.
- **Evidência:**
  - Template de troca: `M8200 C S0` (linha 36), `M8200 R` (42), `M8200 L I[next_extruder]` (44), depois `T[next_extruder]` (53). O `M8200` do `box.cfg` chama os compilados `CR_BOX_CUT`, `CR_BOX_RETRUDE`, `CR_BOX_EXTRUDE`.
  - Log 11–24/12: 34× `Codex CFS ... already loaded; skipping duplicate T command`; **zero** `DXC2 toolchange: waiting for nozzle`; as 3 linhas "DXC2" são de uma descarga manual (12/12 10:57).
  - Logo `_DXC2_PREPARE_TOOLCHANGE` (espera a temperatura antes do corte, `dxc2.cfg:16`), `_DXC2_ANTIDRIP` (173) e `_DXC2_CONFIRMA_CARGA` (240) **não rodam** em troca de print. Rodam só no `T<n>` do console.
- **Causa — CONFIRMADA** (estrutura). **Não verificado:** se `CR_BOX_CUT`/`CR_BOX_RETRUDE` passam pelos overrides `BOX_CUT_MATERIAL` (golpe único) e `BOX_RETRUDE_MATERIAL` (vigia de 72 s). Efeito em falha: **HIPÓTESE** — 10 de 10 trocas saíram limpas em 14/12.
- **O que já protege:** se a carga do `M8200 L` falhar, o `T<n>` seguinte cai na recarga completa do `CODEX_CFS_SELECT`.
- **Conserto mínimo:** **nenhum agora.** Só se uma falha de troca for registrada: testar o caminho do repo de referência (`Tinman-FP`), em que a troca do print passa pelo `T<n>` embrulhado. É mudança de comportamento; precisa de prova antes.
- **Validação física:** passo 5 do plano (≥ 30 trocas com log guardado).

### A7 — Retomada depois de pausa: conserto do duplo "Continuar" nunca foi exercitado

- **Severidade:** MÉDIA. **Área:** troca de filamento / pausa.
- **Evidência:** 13/12: pausa 14:25:26 → 16:12:41 `key16` → 16:13:17 `key111` → 17:25:23 e 17:25:48 `Extruder not hot enough, SET M109 S0` → cancelado 17:36 (peça de 4 h perdida). Conserto em `box_guard.cfg` (`RESUME_EXTERNAL_PROCESS` só chama `RESUME_EXTERNAL` se `pause_resume.is_paused`). Em 14/12 uma retomada **única** depois de 3 h 32 funcionou (06:58:09, compensação 0,054 a 225 °C às 06:59:17).
- **Causa — CONFIRMADA** (nota `resume-duplo-zera-temperatura`). Situação: corrigido no código, **sem teste com dois toques**.
- **Conserto mínimo:** nenhum.
- **Validação física:** pausar um print de teste, tocar Continuar duas vezes seguidas. O console deve mostrar `Continuar ignorado: a impressao nao esta pausada` e o print seguir.

### A8 — Fim de impressão: `key831` → descarga falha → estado velho → `key844` na carga seguinte

- **Severidade:** MÉDIA (1 caso). **Área:** troca de filamento.
- **Evidência:** 12/12 17:32:54 `END_PRINT_Z_SAFE` → 17:33:17 `key831 serial_485 communication timeout [2]` → 17:34:16 `key111` → 17:38:25 job "error". Próximo print: `key844` às 18:10:27 e 18:52:58, carga OK 18:53. Bate com os bugs conhecidos 6 e 7 do `CLAUDE.md`.
- **Causa:** sequência **CONFIRMADA**. Origem do timeout 485 do CFS 2: **HIPÓTESE** (cabo/conector; 1 ocorrência em 13 dias).
- **Conserto mínimo:** nenhum no código. Reapertar o cabo 485 do CFS 2. Depois de um END com erro, seguir a cura do bug 6 (`FIRMWARE_RESTART` + `G28`) **antes** de mandar outro print.
- **Validação física:** contar `key831` nas próximas 2 semanas; se repetir, trocar o cabo.

### A9 — Toque mole (bico sujo) em 3 de 11 malhas

- **Severidade:** BAIXA. **Área:** 1ª camada.
- **Evidência:** `bst_zoft` por toque: malha normal tem mediana 0,015 e máximo 0,020–0,030. 12/12 20:52:23: mediana 0,025, 14 toques ≥ 0,028, 8 refeitos. 13/12 10:14:36: 5 moles, 3 refeitos. 13/12 19:28:40: mediana 0,023, 4 moles, **nenhum refeito** (o firmware só refaz acima de ~0,035).
- **Causa — HIPÓTESE:** gota no bico a 140 °C (seda, CFS a 56–60% de umidade). Toque mole não refeito pode levar ~0,01–0,02 mm de erro para aquele nó. O significado exato de `bst_zoft` não foi lido (blob).
- **Conserto mínimo:** nenhum no código. Trocar a sílica do CFS / secar a seda.
- **Validação física:** olhar o bico depois do `BOX_NOZZLE_CLEAN`, antes da malha. Com filamento seco os toques ≥ 0,028 devem sumir.

### A10 — Compensação térmica de 0,017 mm quando o `G28 Z` sai abaixo de 140,0 °C

- **Severidade:** BAIXA. **Área:** 1ª camada.
- **Evidência:** `get_z_now_comp now_comp:0.017 target_temp:140.00 G28_temp:139.xx` em 8 ocorrências (G28 entre 139,24 e 139,97 °C); 0,000 quando ≥ 140,0. Em 2 partidas apareceu logo antes da malha (13/12 06:37 e 10:14), com centro +0,005 e −0,0165.
- **Causa — HIPÓTESE (baixa):** degrau do blob; 2 casos com sinais opostos, inconclusivo.
- **Conserto mínimo:** nenhum agora. Só registrar: comparar o centro da malha nas partidas com e sem o 0,017.

### A11 — `key839` no slot C em 10/12

- **Severidade:** BAIXA (sem dado). **Área:** troca de filamento.
- **Evidência:** `fault_code_info.json`: 10/12 12:13:58 e 12:55:52, `key839` [1,"C"], 10 h dentro de print de 1 cor (`M8200 P: 1` no arquivo).
- **Causa — HIPÓTESE:** troca automática de carretel (`auto_refill: 1`) para o slot C não achou filamento na posição de extrusão. Logs do dia apagados.
- **Validação física:** provocar um fim de carretel com reserva em outro slot e guardar o log no mesmo dia.

### A12 — Purga: observações

- **Severidade:** INFO. **Área:** troca de filamento.
- `purga_piso = 70` não agiu em nenhuma das 10 trocas de 14/12: todas vieram do Orca acima de 90,5 mm (101–306 mm), e `K2_FLUSH` (`start_print.cfg:491`) só aplica o piso até aí. Total purgado num print de 2 camadas: 2,1 m.
- Todo início de print purga 270 mm (12 de 12), por desenho do template gerado na Central (`calibra.html:4995`).
- `K2_FLUSH` empurra a 374–573 mm/min (15–23 mm³/s, o máximo do filamento). **HIPÓTESE fraca** de moer filamento na purga; nenhum registro.

## 3. Outros (fora de 1ª camada e troca)

| # | Sev. | O que | Evidência | Conserto mínimo |
|---|---|---|---|---|
| O1 | MÉDIA | Prova de falha some em 5 dias | `klippy.log` 176 MB/dia, 5 rotações; disco com 26 GB livres | Script no PC (`scripts/`) que copia `master-server.log*` + cauda do `klippy.log` por SSH no dia da falha |
| O2 | BAIXA | Card 8 extruda 100 mm onde o bico estiver e deixa o bico a 220 °C | `calibra.html:5260-5261`: `M109 S220 / G91 / G1 E100 F60 / G90`, sem estacionar nem `M104 S0` | Acrescentar `M104 S0` no fim; avisar no card para pôr papel embaixo |
| O3 | BAIXA | Documentação que contradiz o estado real | `features/dxc2/README.md` ("SCAFFOLD", "double-cut"); cabeçalho de `k2_mesh_scale.py` ("curvatura MUITO maior que a real", refutado em 08/12); comentário de `_BOX_PURGE_ON_CHANGE` (`start_print.cfg:394-397`, "CODEX_CFS_SELECT NAO roda": roda, 34× no log) | Corrigir os 3 textos |
| O4 | INFO | Sensor do cabeçote `enabled: False` em repouso, mesmo após religar em 21/12 | `GET filament_switch_sensor filament_sensor` | Quem desliga não foi identificado; `filament_detected` continua atualizando |
| O5 | INFO | Spoolman fora do ar agora | `connection refused` (bug conhecido 2, Docker do NAS) | Subir pelo comando do `CLAUDE.local.md` |
| O6 | INFO | `motor-state-guard` não está nos includes instalados | `custom/main.cfg` | Decisão do dono (bug 11 hoje só coberto por `mcu_reset.py`) |
| O7 | INFO | Pausas falsas da IA (código 101) | 06/12 ×6, 07/12 ×2, 08, 09 e 10/12 | Já conhecido; nada novo |
| O8 | INFO | Preparação duplicada | Ritual da Creality (~4 min) + `START_PRINT` repetem alinhamento, limpeza e home | Só custo de tempo |
| O9 | INFO | `key798` 'e' a cada reinício do Klipper | 5× na janela | Conhecido |

## 4. Apontamentos anteriores: situação

- `PRIMEIRA-CAMADA-2026-12-13.md`: C1 aberto (A4); C2 parcialmente tratado no fatiador (aba de 8 mm e ventoinha desligada nas 3 primeiras camadas desde 14/12); C3 aberto (A2, A3). Guarda de idade da malha e soak 20 → 30: não aplicados. Aquele doc atribui a parada de 13/12 a "provável fim de filamento": **não foi** — a roda alimentava normal (A1).
- `AUDITORIA-2026-12-12.md`: item 1 (torre na malha) validado em print real. Os demais não foram reconferidos aqui.
- `HANDOFF-SESSAO-2026-10.md`: "rotation_distance está certo" vale para o extrusor stock; reabrir com o DXC2 (A1).
- `CLAUDE.md`: `mesh_scale = 1.0` e mesa abaulada confirmados de novo (malha de 12/12: cantos −0,70 a −0,83; 18/12: bordas −0,07 a −0,107 numa área de 153 × 70 mm). Nada a reverter.

## 5. O que o dono precisa registrar a cada falha

Sem isto a próxima revisão volta a trabalhar sem prova.

- **Sempre:** data e hora, nome do arquivo, texto ou código da tela (`keyNNN`), slot em uso.
- **Atolamento:** foi durante uma troca de cor (cabeça na calha, atrás) ou no meio da camada? Qual par de filamentos? Guardar o pedaço de filamento tirado (ponta amassada, cogumelo, roída) e fotografar. Sobrou pedaço no sensor do cabeçote?
- **1ª camada:** foto da face de baixo da peça com luz rasante, **já descolada**; posição na mesa; tamanho da peça; se a mesa estava fria ou já quente ao mandar; canto que levantou, se levantou.
- **No mesmo dia:** copiar os logs (O1). Depois de 5 dias o `klippy.log` some; depois de ~2 semanas, o `master-server.log`.

## 6. Não verificado

- Quais falhas o dono teve depois de 18/12: **não existem nos logs**. Se foram antes de 18/12, são as da tabela; se foram de qualidade (sem pausa), só foto resolve.
- `klippy.log` de qualquer falha (retenção de 5 dias).
- Critério exato do `key846` e se `CR_BOX_CUT`/`CR_BOX_RETRUDE` usam os overrides do DXC2 (blob compilado).
- Razão roda ÷ E no CFS 2 e com o extrusor stock (sem dado limpo).
- Registro `2844` sem mensagem em 13/12 16:11:05 (`fault_code_info.json`), na hora da retomada.
- Não lidos: `prime_tower.py` (só grep), componentes de `moonraker-upgrade`, `calibra.html` além dos trechos citados, widgets nativos em `fluidd-k2`, `ANALISE-MALHA-2026-12-08.md`, `AUDITORIA-2026-12-08.md`, `K2-HANDOFF.md`, `FIRMWARE-1.1.7.0.md`, `REFERENCIAS-EXTERNAS.md`.
- Nenhum teste físico foi feito: impressora somente leitura.

## 7. Plano

1. **Sem código, 15 min — medir o extrusor.** Central, card 8, 100 mm a 220 °C, duas vezes, sobra medida com paquímetro. Papel embaixo do bico; desligar o aquecimento ao terminar. Anotar o número **sem aplicar**.
2. **Sem código — acertar o par `rot_dist` + fluxo.** Se entrou ~98 mm: aplicar e salvar no card 8, baixar o fluxo no Orca na mesma proporção, reconferir o zoff com os 9 quadrados. Depois, uma peça de 1 cor > 70 m sem pausa. Passa se não der `key846`.
3. **Sem código — 1ª camada.** (a) Peça pequena de 1 camada com mesa fria × mesa pré-aquecida 15 min, foto e espessura. (b) T0 do doc de 13/12 na chapa do Cubo. (c) Trocar a sílica do CFS.
4. **Código, pequeno, um PR:** soak de 5 min para peça ≤ 150 mm (A2); aviso de malha velha (A3); as 4 linhas do sensor no template e no gerador (A5); script de coleta de logs (O1); `M104 S0` no card 8 (O2); os 3 textos (O3).
5. **Validação do código novo:** multicolor com ≥ 30 trocas usando os dois CFS, logs copiados no mesmo dia, duplo "Continuar" testado numa pausa provocada (A7). Só mexer no caminho da troca (A6) se uma falha de troca for registrada aqui.
