<#
.SYNOPSIS
  Instala o Barnes Maze numa máquina Windows do laboratório (US-30).

.DESCRIPTION
  Pode ser rodado de novo quantas vezes for preciso: cada passo confere o que já está
  feito e só faz o que falta. Não precisa de Node nem de Docker. Passos:

    1. uv (gerenciador de pacotes) e Python 3.11
    2. dependências travadas no uv.lock, com TODOS os extras num comando só
       (anotacao, web, longitudinal; pose só se houver GPU NVIDIA)
    3. pastas de dados (data/, models/)
    4. arquivo .env (conexão com o banco)
    5. PostgreSQL nativo e migrações (barnes db migrate)
    6. fila de jobs do assistente web (servidor compatível com Redis na porta 6380)
    7. pesos do modelo de pose (zip com hash conferido), se fornecidos
    8. build do assistente web (web/frontend/dist)

.PARAMETER Modelo
  Zip com os pesos do modelo de pose (models/<id>/), gerado por scripts\empacotar.ps1.

.PARAMETER ModeloSha256
  Hash SHA-256 esperado do zip. Sem ele, o script procura o arquivo "<zip>.sha256".

.PARAMETER DatabaseUrl
  Conexão do PostgreSQL nativo, ex.: postgresql://barnes:SENHA@localhost:5432/barnes.
  Só é gravada no .env quando ele ainda não existe.

.PARAMETER SemPose
  Não instala o extra pose mesmo com GPU NVIDIA.

.PARAMETER DryRun
  Só mostra o que seria feito, sem instalar nem alterar nada.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\instalar.ps1 -DatabaseUrl "postgresql://barnes:SENHA@localhost:5432/barnes"
#>
[CmdletBinding()]
param(
    [string]$Modelo,
    [string]$ModeloSha256,
    [string]$DatabaseUrl,
    [switch]$SemPose,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz
$Pendencias = New-Object System.Collections.Generic.List[string]

function Passo([string]$Texto) { Write-Host ""; Write-Host "==> $Texto" -ForegroundColor Cyan }
function Ok([string]$Texto) { Write-Host "    OK: $Texto" -ForegroundColor Green }
function Aviso([string]$Texto) { Write-Host "    ATENÇÃO: $Texto" -ForegroundColor Yellow; $script:Pendencias.Add($Texto) }
function Info([string]$Texto) { Write-Host "    $Texto" }

function Executar([string]$Descricao, [scriptblock]$Comando) {
    if ($DryRun) { Info "[simulação] $Descricao"; return $true }
    Info $Descricao
    & $Comando
    return ($LASTEXITCODE -eq 0 -or $null -eq $LASTEXITCODE)
}

function Porta-Aberta([string]$Servidor, [int]$Porta) {
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $tentativa = $cliente.BeginConnect($Servidor, $Porta, $null, $null)
        if (-not $tentativa.AsyncWaitHandle.WaitOne(1500)) { return $false }
        $cliente.EndConnect($tentativa)
        return $true
    } catch { return $false } finally { $cliente.Close() }
}

Write-Host "Instalação do Barnes Maze em $Raiz" -ForegroundColor Cyan
if ($DryRun) { Write-Host "(simulação: nada será instalado nem alterado)" -ForegroundColor Yellow }

# --- 1. uv e Python 3.11 ---------------------------------------------------------------
Passo "1/8 uv e Python 3.11"
$uv = Get-Command uv -ErrorAction SilentlyContinue
if ($uv) {
    Ok "uv encontrado: $($uv.Source)"
} else {
    Info "uv não encontrado. Instalando pelo instalador oficial (https://astral.sh/uv)..."
    if (-not $DryRun) {
        Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
        $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
        if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
            throw "O uv foi instalado, mas não está no PATH. Feche e abra o PowerShell e rode este script de novo."
        }
    }
    Ok "uv instalado"
}
Executar "uv python install 3.11" { uv python install 3.11 } | Out-Null

# --- 2. Dependências -------------------------------------------------------------------
Passo "2/8 Dependências (uv.lock)"
$extras = @("--extra", "anotacao", "--extra", "web", "--extra", "longitudinal")
$temGpu = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
if ($temGpu -and -not $SemPose) {
    $extras += @("--extra", "pose")
    Info "GPU NVIDIA encontrada: o extra pose (SLEAP-NN, PyTorch CUDA) também será instalado."
} else {
    Info "Sem GPU NVIDIA (ou -SemPose): o extra pose não é instalado. A inferência de pose real exige GPU; o modo demonstração funciona sem ela."
}
# Todos os extras num comando só: um `uv sync` sem um extra o desinstala.
$sincronizou = Executar "uv sync --locked $($extras -join ' ')" { uv sync --locked @extras }
if (-not $sincronizou) {
    Aviso "uv sync falhou; tentando de novo com --native-tls (certificado da rede institucional)."
    $sincronizou = Executar "uv sync --locked --native-tls $($extras -join ' ')" { uv sync --locked --native-tls @extras }
    if (-not $sincronizou) { throw "Não foi possível instalar as dependências. Veja 'Problemas comuns' no manual." }
}
Ok "dependências instaladas"

# --- 3. Pastas -------------------------------------------------------------------------
Passo "3/8 Pastas de dados"
foreach ($pasta in @("data\raw", "data\annotations", "data\interim", "data\processed", "models")) {
    if (Test-Path $pasta) { Ok "$pasta já existe" }
    elseif ($DryRun) { Info "[simulação] criar $pasta" }
    else { New-Item -ItemType Directory -Force $pasta | Out-Null; Ok "$pasta criada" }
}

# --- 4. .env ---------------------------------------------------------------------------
Passo "4/8 Arquivo .env (conexão com o banco)"
if (Test-Path ".env") {
    Ok ".env já existe; não foi alterado"
} elseif ($DryRun) {
    Info "[simulação] copiar .env.example para .env"
} else {
    Copy-Item ".env.example" ".env"
    if ($DatabaseUrl) {
        $conteudo = Get-Content ".env" -Encoding UTF8 | ForEach-Object {
            if ($_ -match "^BARNES_DATABASE_URL=") { "BARNES_DATABASE_URL=$DatabaseUrl" } else { $_ }
        }
        Set-Content ".env" $conteudo -Encoding UTF8
        Ok ".env criado com a conexão informada"
    } else {
        Aviso ".env criado a partir do .env.example, que aponta para o banco de DESENVOLVIMENTO (porta 5433). Edite BARNES_DATABASE_URL para o PostgreSQL do laboratório (porta 5432) e rode este script de novo."
    }
}

# --- 5. PostgreSQL e migrações ---------------------------------------------------------
Passo "5/8 PostgreSQL nativo e migrações"
$servico = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $servico) {
    Aviso "Nenhum serviço PostgreSQL encontrado. Instale o PostgreSQL 16+ (instalador EDB) seguindo a seção 1.3 do manual e rode este script de novo."
} elseif ($servico.Status -ne "Running") {
    Aviso "O serviço $($servico.Name) está parado. Inicie-o em Serviços do Windows (ou 'Start-Service $($servico.Name)' como administrador)."
} else {
    Ok "serviço $($servico.Name) rodando"
    if (-not (Executar "uv run --no-sync barnes db migrate" { uv run --no-sync barnes db migrate })) {
        Aviso "As migrações falharam. Confira BARNES_DATABASE_URL no .env e se o banco e o usuário existem (manual, seção 1.3)."
    } else {
        Ok "banco atualizado (barnes db migrate)"
    }
}

# --- 6. Fila do assistente web ---------------------------------------------------------
Passo "6/8 Fila de jobs do assistente web (porta 6380)"
if (Porta-Aberta "127.0.0.1" 6380) {
    Ok "há um servidor de fila respondendo em localhost:6380"
} else {
    Aviso "Nenhuma fila em localhost:6380. O assistente web precisa de um servidor compatível com Redis Streams. O Garnet NÃO funciona com o RQ (sem Redis Streams, teste de 28/11/2026). Use o Valkey: 'podman run -d --name barnes-valkey -p 6380:6379 valkey/valkey:8.1.12-alpine' (Podman Desktop) ou o Valkey no WSL (manual, seção 1.4). A linha de comando funciona sem fila."
}

# --- 7. Modelo de pose -----------------------------------------------------------------
Passo "7/8 Pesos do modelo de pose"
if (-not $Modelo) {
    Info "Nenhum modelo informado (-Modelo). Sem modelo treinado, use o modo demonstração do assistente web (trajetória sintética, não é dado experimental)."
} elseif (-not (Test-Path $Modelo)) {
    Aviso "Arquivo do modelo não encontrado: $Modelo"
} else {
    $esperado = $ModeloSha256
    if (-not $esperado -and (Test-Path "$Modelo.sha256")) {
        $esperado = ((Get-Content "$Modelo.sha256" -Raw).Trim() -split "\s+")[0]
    }
    $hash = (Get-FileHash $Modelo -Algorithm SHA256).Hash.ToLower()
    if (-not $esperado) {
        Aviso "Sem hash esperado (-ModeloSha256 ou $Modelo.sha256): o modelo não foi conferido nem copiado."
    } elseif ($hash -ne $esperado.ToLower()) {
        throw "O hash do modelo não confere (esperado $esperado, obtido $hash). O arquivo está corrompido ou não é o entregue."
    } else {
        Ok "hash do modelo confere ($hash)"
        $marca = Join-Path "models" (".instalado-" + [IO.Path]::GetFileNameWithoutExtension($Modelo) + ".sha256")
        if ((Test-Path $marca) -and ((Get-Content $marca -Raw).Trim() -eq $hash)) {
            Ok "este modelo já estava instalado em models\"
        } elseif ($DryRun) {
            Info "[simulação] extrair $Modelo para models\"
        } else {
            Expand-Archive -Path $Modelo -DestinationPath "models" -Force
            Set-Content $marca $hash -Encoding ASCII
            Ok "modelo extraído para models\"
        }
    }
}

# --- 8. Build do assistente web --------------------------------------------------------
Passo "8/8 Assistente web (build estático)"
if (Test-Path "web\frontend\dist\index.html") {
    Ok "build do front presente (web\frontend\dist); servido pela própria API, sem Node"
} else {
    Aviso "web\frontend\dist não existe: o pacote veio sem o build do front. Peça à equipe o pacote gerado por scripts\empacotar.ps1."
}

Write-Host ""
if ($Pendencias.Count -eq 0) {
    Write-Host "Instalação concluída. Para abrir o assistente: scripts\iniciar.ps1" -ForegroundColor Green
} else {
    Write-Host "Instalação concluída com $($Pendencias.Count) pendência(s):" -ForegroundColor Yellow
    foreach ($p in $Pendencias) { Write-Host " - $p" -ForegroundColor Yellow }
    Write-Host "Resolva as pendências e rode este script de novo (ele só refaz o que falta)." -ForegroundColor Yellow
}
