<#
.SYNOPSIS
  Abre o assistente web do Barnes Maze (US-30): servidor, worker e navegador.

.DESCRIPTION
  Sobe o worker da fila (RQ) numa janela própria, sobe o servidor (uvicorn, que também
  entrega o front já construído em web/frontend/dist) e abre o navegador em
  http://127.0.0.1:<Porta>/. Feche as duas janelas para encerrar.

  Pré-requisitos: scripts\instalar.ps1 já rodado, PostgreSQL rodando e um servidor de
  fila compatível com Redis Streams em localhost:6380 (Valkey; ver o manual).

.PARAMETER Porta
  Porta do servidor web (padrão 8000).

.PARAMETER DryRun
  Só confere os pré-requisitos e mostra o que seria iniciado.
#>
[CmdletBinding()]
param(
    [int]$Porta = 8000,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz

function Porta-Aberta([string]$Servidor, [int]$PortaTcp) {
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $tentativa = $cliente.BeginConnect($Servidor, $PortaTcp, $null, $null)
        if (-not $tentativa.AsyncWaitHandle.WaitOne(1500)) { return $false }
        $cliente.EndConnect($tentativa)
        return $true
    } catch { return $false } finally { $cliente.Close() }
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv não encontrado. Rode scripts\instalar.ps1 primeiro."
}
if (-not (Test-Path "web\frontend\dist\index.html")) {
    Write-Host "ATENÇÃO: web\frontend\dist não existe; o navegador vai mostrar como gerar o build. A API funciona mesmo assim." -ForegroundColor Yellow
}
if (-not (Porta-Aberta "127.0.0.1" 6380)) {
    throw "Nenhuma fila em localhost:6380. Inicie o Valkey (ex.: 'podman start barnes-valkey') e tente de novo. Veja 'Problemas comuns' no manual."
}
if (Porta-Aberta "127.0.0.1" $Porta) {
    throw "A porta $Porta já está em uso (o assistente já está aberto?). Use -Porta 8001 ou feche a outra janela."
}

$endereco = "http://127.0.0.1:$Porta/"
$worker = "Set-Location '$Raiz'; uv run --no-sync python -m web.backend.worker"
$servidor = "Set-Location '$Raiz'; uv run --no-sync uvicorn web.backend.app.main:app --host 127.0.0.1 --port $Porta"

if ($DryRun) {
    Write-Host "[simulação] janela 1 (worker):   $worker"
    Write-Host "[simulação] janela 2 (servidor): $servidor"
    Write-Host "[simulação] navegador:           $endereco"
    return
}

Start-Process powershell -ArgumentList @("-NoExit", "-Command", $worker) | Out-Null
Start-Process powershell -ArgumentList @("-NoExit", "-Command", $servidor) | Out-Null

Write-Host "Aguardando o servidor em $endereco ..."
for ($i = 0; $i -lt 60; $i++) {
    if (Porta-Aberta "127.0.0.1" $Porta) { break }
    Start-Sleep -Seconds 1
}
if (-not (Porta-Aberta "127.0.0.1" $Porta)) {
    throw "O servidor não respondeu em 60 s. Veja a mensagem de erro na janela do servidor (banco inacessível? migração pendente?)."
}
Start-Process $endereco
Write-Host "Assistente aberto em $endereco. Para encerrar, feche as janelas do worker e do servidor." -ForegroundColor Green
