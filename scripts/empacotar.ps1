<#
.SYNOPSIS
  Gera o pacote de entrega do Barnes Maze (US-30). Uso da EQUIPE, não do laboratório.

.DESCRIPTION
  O pacote não é um executável (sem PyInstaller/Nuitka). Ele é:
    - o repositório num commit marcado (a tag é criada pelo usuário; o script só sugere
      o comando);
    - o uv.lock (já versionado);
    - os scripts de instalação (scripts\instalar.ps1, scripts\iniciar.ps1);
    - o build estático do front (web\frontend\dist), gerado aqui com npm;
    - o modelo de pose em zip, com o hash SHA-256 ao lado;
    - docs\licencas.md atualizado.

  Gera tudo em pacote\ (ignorado pelo Git). Precisa de Node/npm e do uv nesta máquina.

.PARAMETER Modelo
  Pasta do modelo a empacotar (ex.: models\<id>). Sem ela, o pacote vai sem modelo.

.PARAMETER DryRun
  Só mostra o que seria feito.
#>
[CmdletBinding()]
param(
    [string]$Modelo,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz
$Saida = Join-Path $Raiz "pacote"

function Passo([string]$Texto) { Write-Host ""; Write-Host "==> $Texto" -ForegroundColor Cyan }

Passo "Estado do repositório (só leitura)"
$sujo = git status --porcelain
$commit = git rev-parse --short HEAD
if ($sujo) {
    Write-Host "ATENÇÃO: há alterações não commitadas. O pacote deve sair de um commit limpo e marcado." -ForegroundColor Yellow
}
Write-Host "Commit: $commit"

Passo "Build do front (web\frontend\dist)"
if ($DryRun) {
    Write-Host "[simulação] npm ci; npm run build (em web\frontend)"
} else {
    Push-Location "web\frontend"
    try {
        npm ci
        if ($LASTEXITCODE -ne 0) { throw "npm ci falhou." }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "npm run build falhou." }
    } finally { Pop-Location }
}

Passo "Auditoria de licenças (docs\licencas.md)"
if ($DryRun) { Write-Host "[simulação] uv run --no-sync python scripts\auditar_licencas.py" }
else { uv run --no-sync python scripts\auditar_licencas.py }

Passo "Modelo de pose"
if (-not $Modelo) {
    Write-Host "Sem -Modelo: o pacote vai sem pesos (o laboratório usa o modo demonstração)."
} elseif (-not (Test-Path $Modelo -PathType Container)) {
    throw "Pasta do modelo não encontrada: $Modelo"
} else {
    $nome = Split-Path -Leaf $Modelo
    $zip = Join-Path $Saida "$nome.zip"
    if ($DryRun) {
        Write-Host "[simulação] compactar $Modelo em $zip e gravar $zip.sha256"
    } else {
        New-Item -ItemType Directory -Force $Saida | Out-Null
        if (Test-Path $zip) { Remove-Item $zip }
        # O zip contém a pasta <id>\, que o instalador extrai dentro de models\.
        Compress-Archive -Path $Modelo -DestinationPath $zip
        $hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
        Set-Content "$zip.sha256" "$hash  $nome.zip" -Encoding ASCII
        Write-Host "Modelo: $zip"
        Write-Host "SHA-256: $hash"
    }
}

Passo "Próximos passos (o usuário executa)"
Write-Host "1. Commit de tudo e a tag da entrega, por exemplo:"
Write-Host "     git tag -a v1.0.0 -m 'Entrega final' ; git push origin v1.0.0"
Write-Host "2. Copiar para o laboratório: o repositório nessa tag, web\frontend\dist e o conteúdo de pacote\."
Write-Host "3. No laboratório: scripts\instalar.ps1 (ver docs\manual-usuario.md, seção 1)."
