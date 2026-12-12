; ===== PLACAS NOMEADAS (Z-offset por placa) =====
; Troca muito de build plate? Adicione PLATE=<nome> na linha START_PRINT abaixo
; (ex. ...CURR_BED_TYPE="{curr_bed_type}" PLATE=texturizada_antiga ADAPTIVE=1).
; Cada PLATE vira uma placa propria com Z-offset proprio, registrada sozinha e
; listada na Central. Dica: crie um PERFIL de impressora por placa fisica, cada
; um com seu PLATE=. Sem PLATE, usa o CURR_BED_TYPE (comportamento de sempre).
; =================================================
{if curr_bed_type=="Customized Plate"}
START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single] CHAMBER_TEMP=[overall_chamber_temperature] MATERIAL={filament_type[initial_tool]} CURR_BED_TYPE="{curr_bed_type}" ADAPTIVE=1
{else}
START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single] CHAMBER_TEMP=[overall_chamber_temperature] MATERIAL={filament_type[initial_tool]} CURR_BED_TYPE="{curr_bed_type}" ADAPTIVE=1
{endif}

{if multicolor_method}
M83
M8200 P S[initial_no_support_extruder]
M220 S100
G0 Y200 F12000
G0 X10
SET_VELOCITY_LIMIT ACCEL=5000 ACCEL_TO_DECEL=25000
G0 F30000

M8200 C S0
SET_VELOCITY_LIMIT ACCEL=5000 ACCEL_TO_DECEL=5000
G0 Y345 F18000
G0 X139
G0 Y378
G0 X133
M8200 R
M104 S[nozzle_temperature_range_high[initial_no_support_extruder]]
M8200 L I[initial_no_support_extruder]
M106 S0
M106 P2 S0
T[initial_no_support_extruder]

; FLUSH_START
M106 S30
G1 F60
M400
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60

M400
M106 S255
G4 P5000
M106 S30
G1 E-[retract_length_toolchange[initial_no_support_extruder]] F1800
; FLUSH_END

; WIPE
SET_VELOCITY_LIMIT ACCEL=5000 ACCEL_TO_DECEL=5000
G0 X160 F12000
G0 X135

G0 X160 Y374 F12000
G0 X161.17 Y376.83 F10000
G0 X164 Y378 F10000
G0 X166.83 Y376.83 F10000
G0 X168 Y374 F10000
G0 X166.83 Y371.17 F10000
G0 X164 Y370 F10000
G0 X161.17 Y371.17 F10000
G0 X160 Y374 F10000
G0 X170 Y374 F12000
G0 X168.83 Y376.83 F10000
G0 X166 Y378 F10000
G0 X163.17 Y376.83 F10000
G0 X162 Y374 F10000
G0 X163.17 Y371.17 F10000
G0 X166 Y370 F10000
G0 X168.83 Y371.17 F10000
G0 X170 Y374 F10000

G0 X160 Y378 F12000
G0 X133 Y378 F12000
G0 X160 Y378 F12000
G0 X133 Y378 F12000
G0 X160 Y378 F12000
G0 X133 Y378 F12000

; FLUSH_START
G1 F60
M400
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60

M400
M106 S255
G4 P5000
M106 S30
G1 E-[retract_length_toolchange[initial_no_support_extruder]] F1800
; FLUSH_END

; WIPE
SET_VELOCITY_LIMIT ACCEL=5000 ACCEL_TO_DECEL=5000
G0 X160 F12000
G0 X135

G0 X160 Y374 F12000
G0 X161.17 Y376.83 F10000
G0 X164 Y378 F10000
G0 X166.83 Y376.83 F10000
G0 X168 Y374 F10000
G0 X166.83 Y371.17 F10000
G0 X164 Y370 F10000
G0 X161.17 Y371.17 F10000
G0 X160 Y374 F10000
G0 X170 Y374 F12000
G0 X168.83 Y376.83 F10000
G0 X166 Y378 F10000
G0 X163.17 Y376.83 F10000
G0 X162 Y374 F10000
G0 X163.17 Y371.17 F10000
G0 X166 Y370 F10000
G0 X168.83 Y371.17 F10000
G0 X170 Y374 F10000

G0 X160 Y378 F12000
G0 X133 Y378 F12000
G0 X160 Y378 F12000
G0 X133 Y378 F12000
G0 X160 Y378 F12000
G0 X133 Y378 F12000

; FLUSH_START
G1 F60
M400
M104 S[nozzle_temperature_initial_layer]
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60
G1 E{90 * 0.18} F{filament_max_volumetric_speed[initial_no_support_extruder]/2.4053*60}
G1 E{90 * 0.02} F60

M400
M106 S255
G4 P5000
M106 S0
G1 E-[retract_length_toolchange[initial_no_support_extruder]] F1800
; FLUSH_END

; WIPE
SET_VELOCITY_LIMIT ACCEL=5000 ACCEL_TO_DECEL=5000
G0 X160 F12000
G0 X135

G0 X160 Y374 F12000
G0 X161.17 Y376.83 F10000
G0 X164 Y378 F10000
G0 X166.83 Y376.83 F10000
G0 X168 Y374 F10000
G0 X166.83 Y371.17 F10000
G0 X164 Y370 F10000
G0 X161.17 Y371.17 F10000
G0 X160 Y374 F10000
G0 X170 Y374 F12000
G0 X168.83 Y376.83 F10000
G0 X166 Y378 F10000
G0 X163.17 Y376.83 F10000
G0 X162 Y374 F10000
G0 X163.17 Y371.17 F10000
G0 X166 Y370 F10000
G0 X168.83 Y371.17 F10000
G0 X170 Y374 F10000

G0 X160 Y378 F12000
G0 X133 Y378 F12000
G0 X160 Y378 F12000
G0 X133 Y378 F12000
G0 X160 Y378 F12000
G0 X133 Y378 F12000

M8200 O
M204 S2000
M83
M109 S[nozzle_temperature_initial_layer]
LINE_PURGE

{else}
T[initial_no_support_extruder]
M204 S2000
M83
M109 S[nozzle_temperature_initial_layer]
; flush + limpeza do bico (incondicional) apos carregar o filamento inicial: 1
; cor no Creality Print nao roda o FLUSH multicolor acima, entao a cor velha
; sangrava. Aqui sempre purga e limpa pra comecar sem sujeira. Tune purge_mm no
; macro _BOX_PURGE_ON_CHANGE (start_print.cfg) se quiser mais/menos flush.
_BOX_PURGE_ON_CHANGE
LINE_PURGE
{endif}
