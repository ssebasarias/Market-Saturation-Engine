# Vigilante del vectorizador con conciencia de memoria (orquestador-noche-27, 2026-09-27).
# Arranca el vectorizador SigLIP (venv .venv, D-391) solo si no corre ningún paso pesado de otro actor y la memoria
# comprometida está por debajo de $StartBelowGB; lo detiene si sube de $StopAboveGB (se reanuda sin pérdida: los
# productos sin embedding siguen pendientes). Registra cada decisión en raw_data/logs/vectorizer-watch.log.
param(
    [double]$StartBelowGB = 47,
    [double]$StopAboveGB = 57,
    [int]$IntervalSec = 120
)
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Log = Join-Path $Root 'raw_data\logs\vectorizer-watch.log'
$VecLog = Join-Path $Root 'raw_data\logs\vectorizer-20260927.log'
$Py = Join-Path $Root '.venv\Scripts\python.exe'
$Heavy = 'score_winners_v2|build_clusters_v2|build_candidate_pairs|score_pairs|train_pair_scorer|build_supplier_groups|bands_v4_|embed_titles|extract_concepts'

function Write-Log($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Out-File -FilePath $Log -Append -Encoding utf8 }
function Get-CommitGB { $os = Get-CimInstance Win32_OperatingSystem; [math]::Round(($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1MB, 1) }

$proc = $null
Write-Log "inicio: arrancar < $StartBelowGB GB, parar > $StopAboveGB GB, cada $IntervalSec s"
while ($true) {
    $commit = Get-CommitGB
    $heavy = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match $Heavy })
    $running = $proc -and -not $proc.HasExited
    if ($running -and $commit -gt $StopAboveGB) {
        Write-Log "PARA vectorizador (pid $($proc.Id)): commit $commit GB > $StopAboveGB"
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($proc.Id)" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        $proc = $null
    } elseif (-not $running -and $heavy.Count -eq 0 -and $commit -lt $StartBelowGB) {
        Write-Log "ARRANCA vectorizador: commit $commit GB, sin pasos pesados"
        $env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONUTF8 = '1'; $env:VECTORIZER_TEXT_PER_CYCLE = '0'; $env:VECTORIZER_COMPILE = 'false'
        "=== vectorizer start $(Get-Date -Format 'HH:mm') (vigilante, venv MSE) ===" | Out-File -FilePath $VecLog -Append -Encoding utf8
        $stamp = Get-Date -Format 'yyyyMMdd-HHmm'
        $out = Join-Path $Root "raw_data\logs\vectorizer-watch-$stamp.out.log"
        $err = Join-Path $Root "raw_data\logs\vectorizer-watch-$stamp.err.log"
        $proc = Start-Process -FilePath $Py -ArgumentList 'manage.py','unified_product_winner','--stage','vectorizer','--skip-checks','--max-cycles','600' `
            -WorkingDirectory $Root -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -WindowStyle Hidden
        Write-Log "  pid $($proc.Id), logs vectorizer-watch-$stamp.{out,err}.log"
    } elseif (-not $running -and ($heavy.Count -gt 0 -or $commit -ge $StartBelowGB)) {
        Write-Log "espera: commit $commit GB, pasos pesados $($heavy.Count)"
    }
    Start-Sleep -Seconds $IntervalSec
}
