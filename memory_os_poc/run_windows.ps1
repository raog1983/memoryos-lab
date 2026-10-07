param([switch]$AgentComparison)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Assert-Exit([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step falhou (codigo $LASTEXITCODE)." }
}
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw 'Instale Python 3.11 ou superior com o launcher py e execute novamente.'
}
$UseExisting = -not [string]::IsNullOrWhiteSpace($env:DATABASE_URL)
if (-not $UseExisting) {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Instale e abra Docker Desktop, ou configure DATABASE_URL para um Postgres de testes.'
    }
    docker info *> $null
    Assert-Exit 'Docker Desktop precisa estar aberto'
}
py -3 -m venv .venv
Assert-Exit 'Criacao do ambiente Python'
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $Python -m pip install -r requirements.txt
Assert-Exit 'Instalacao das dependencias'
& $Python -m unittest test_model test_evaluation -v
Assert-Exit 'Testes locais'
$StartedDocker = $false
try {
    if (-not $UseExisting) {
        $StartedDocker = $true
        docker compose up -d --wait
        Assert-Exit 'Inicializacao do banco'
        $env:DATABASE_URL = 'postgresql://memory_poc:disposable_poc_only@localhost:55432/memory_poc'
    }
    & $Python run_integration.py
    Assert-Exit 'Testes com 50 conexoes'
    if ($AgentComparison) {
        if ([string]::IsNullOrWhiteSpace($env:OPENAI_API_KEY) -or [string]::IsNullOrWhiteSpace($env:OPENAI_MODEL)) {
            throw 'Banco validado. Configure OPENAI_API_KEY e OPENAI_MODEL localmente para a comparacao com LLM.'
        }
        & $Python compare_experiment.py
        Assert-Exit 'Comparacao com LLM'
    }
    Write-Host 'Resultado salvo em integration_results.json.'
} finally {
    if ($StartedDocker) {
        docker compose down
        Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    }
}
