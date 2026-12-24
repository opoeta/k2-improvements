# Copia os logs da K2 para o PC no mesmo dia da falha (o klippy.log some em ~5 dias,
# o master-server.log em ~2 semanas). So leitura na impressora.
# Uso: powershell -File scripts\coletar_logs.ps1 [-Ip 10.10.1.240] [-Destino <pasta>]
param(
    [string]$Ip = "10.10.1.240",
    [string]$Destino = (Join-Path ([Environment]::GetFolderPath("MyDocuments")) "k2-logs")
)
$ErrorActionPreference = "Stop"
$pasta = Join-Path $Destino (Get-Date -Format "yyyy-MM-dd_HHmm")
New-Item -ItemType Directory -Force -Path $pasta | Out-Null

scp -O -q "root@${Ip}:/mnt/UDISK/creality/userdata/log/master-server.log*" $pasta
if ($LASTEXITCODE -ne 0) { Write-Warning "master-server.log nao copiado" }
scp -O -q "root@${Ip}:/mnt/UDISK/creality/userdata/fault_code/fault_code_info.json" $pasta
if ($LASTEXITCODE -ne 0) { Write-Warning "fault_code_info.json nao copiado" }
# klippy.log do dia inteiro (ate ~170 MB): 100 mil linhas do final cobriam so ~2 h e a falha
# da madrugada ja nao estava la. Os dias anteriores ficam na impressora por 5 dias.
scp -O -q "root@${Ip}:/mnt/UDISK/printer_data/logs/klippy.log" $pasta
if ($LASTEXITCODE -ne 0) { Write-Warning "klippy.log nao copiado" }

Get-ChildItem $pasta | Select-Object Name, Length
Write-Output "Logs em $pasta"
