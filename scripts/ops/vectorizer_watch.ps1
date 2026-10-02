# Vigilante del vectorizador con conciencia de memoria (orquestador-noche-27, 2026-09-27).
# Arranca el vectorizador SigLIP (venv .venv, D-391) solo si no corre ningún paso pesado de otro actor y la memoria
# comprometida está por debajo de $StartBelowGB; lo detiene si sube de $StopAboveGB O si aparece cualquier paso pesado
# (H-650 / D-630: el inactivo retiene 5-7 GB de RAM y ~3 GB de VRAM; se reanuda sin pérdida: los productos sin
# embedding siguen pendientes). Paso pesado = `manage.py <cmd>` salvo `unified_product_winner --stage loader|vectorizer`
# y `runserver`, o `scripts/**/*.py` (ver vectorizer_watch_lib.ps1; pruebas en vectorizer_watch.tests.ps1). Registra cada decisión en raw_data/logs/vectorizer-watch.log.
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
. (Join-Path $PSScriptRoot 'vectorizer_watch_lib.ps1')

function Write-Log($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Out-File -FilePath $Log -Append -Encoding utf8 }
function Get-CommitGB { $os = Get-CimInstance Win32_OperatingSystem; [math]::Round(($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1MB, 1) }

$proc = $null
Write-Log "inicio (pid $PID): arrancar < $StartBelowGB GB, parar > $StopAboveGB GB o ante cualquier paso pesado, cada $IntervalSec s"
while ($true) {
    $commit = Get-CommitGB
    $heavy = @(Get-HeavyProcesses -Processes (Get-CimInstance Win32_Process -Filter "Name like 'py%'") -SelfPid $PID)
    $desc = ($heavy | Select-Object -First 5 | ForEach-Object { "pid $($_.ProcessId) $($_.Reason)" }) -join '; '
    $running = [bool]($proc -and -not $proc.HasExited)
    $d = Get-WatchDecision -Running $running -HeavyCount $heavy.Count -CommitGB $commit -StartBelowGB $StartBelowGB -StopAboveGB $StopAboveGB -HeavyDesc $desc
    if ($d.Action -eq 'stop') {
        Write-Log "PARA vectorizador (pid $($proc.Id)): $($d.Reason); commit $commit GB"
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($proc.Id)" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        $proc = $null
    } elseif ($d.Action -eq 'start') {
        Write-Log "ARRANCA vectorizador: $($d.Reason)"
        $env:PYTHONIOENCODING = 'utf-8'; $env:PYTHONUTF8 = '1'; $env:VECTORIZER_TEXT_PER_CYCLE = '0'; $env:VECTORIZER_COMPILE = 'false'
        "=== vectorizer start $(Get-Date -Format 'HH:mm') (vigilante, venv MSE) ===" | Out-File -FilePath $VecLog -Append -Encoding utf8
        $stamp = Get-Date -Format 'yyyyMMdd-HHmm'
        $out = Join-Path $Root "raw_data\logs\vectorizer-watch-$stamp.out.log"
        $err = Join-Path $Root "raw_data\logs\vectorizer-watch-$stamp.err.log"
        $proc = Start-Process -FilePath $Py -ArgumentList 'manage.py','unified_product_winner','--stage','vectorizer','--skip-checks','--max-cycles','600' `
            -WorkingDirectory $Root -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -WindowStyle Hidden
        Write-Log "  pid $($proc.Id), logs vectorizer-watch-$stamp.{out,err}.log"
    } elseif ($d.Action -eq 'wait') {
        Write-Log "espera: $($d.Reason); commit $commit GB"
    }
    Start-Sleep -Seconds $IntervalSec
}
