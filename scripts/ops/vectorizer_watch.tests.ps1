# Pruebas del vigilante sin pipeline real. Uso: powershell -File scripts/ops/vectorizer_watch.tests.ps1 [-Smoke]
# (El Pester instalado es 3.4, incompatible con la sintaxis moderna: script plano con PASS/FAIL.)
# -Smoke ademas lanza un proceso falso `py -c "import time; time.sleep(60)  # manage.py score_winners_v2"`,
# lo busca con la consulta real (Win32_Process) y lo mata al final. No toca ningun proceso ajeno.
param([switch]$Smoke)
. (Join-Path $PSScriptRoot 'vectorizer_watch_lib.ps1')
$fail = 0
function Check($name, $got, $want) {
    if ("$got" -eq "$want") { Write-Host "PASS  $name" } else { Write-Host "FAIL  $name  (got '$got', want '$want')"; $script:fail++ }
}
function Classify($c) { $r = Get-HeavyReason -CommandLine $c; if ($r) { $r } else { 'ligero' } }
# --- que cuenta como pesado
Check 'score_winners_v2' (Classify 'py manage.py score_winners_v2 --build cv2.9') 'manage.py score_winners_v2'
Check 'score_candidate_pairs' (Classify 'C:\x\.venv\Scripts\python.exe manage.py score_candidate_pairs') 'manage.py score_candidate_pairs'
Check 'comando nuevo desconocido' (Classify 'python manage.py cualquier_cosa_nueva') 'manage.py cualquier_cosa_nueva'
Check 'embed_titles' (Classify 'py manage.py embed_titles --only-missing') 'manage.py embed_titles'
Check 'unified stage cluster' (Classify 'py manage.py unified_product_winner --stage cluster') 'manage.py unified_product_winner'
Check 'unified sin stage' (Classify 'py manage.py unified_product_winner --loop') 'manage.py unified_product_winner'
Check 'unified loader' (Classify 'py manage.py unified_product_winner --stage loader --max-cycles 3') 'ligero'
Check 'unified vectorizer' (Classify 'python.exe manage.py unified_product_winner --stage vectorizer --skip-checks --max-cycles 600') 'ligero'
Check 'unified --stage=vectorizer' (Classify 'python manage.py unified_product_winner --stage=vectorizer') 'ligero'
Check 'runserver' (Classify 'py manage.py runserver 8024') 'ligero'
Check 'manage.py entre comillas' (Classify '"python.exe" "manage.py" score_pairs') 'manage.py score_pairs'
Check 'explorer_report.py' (Classify 'py scripts\explorer_report.py --x') 'scripts/explorer_report.py'
Check 'script con barra /' (Classify 'py scripts/ops/algo_report.py') 'scripts/algo_report.py'
Check 'sonda del vectorizador' (Classify 'py scripts\vectorizer_memory_probe.py') 'ligero'
Check 'otra cosa (pytest)' (Classify 'py -m pytest -q tests/x.py') 'ligero'
Check 'linea vacia' (Classify '') 'ligero'
# --- exclusion del propio vigilante y de procesos no python
$procs = @(
    [pscustomobject]@{ ProcessId = 10; Name = 'python.exe'; CommandLine = 'py manage.py score_winners_v2' },
    [pscustomobject]@{ ProcessId = 11; Name = 'python.exe'; CommandLine = 'py manage.py unified_product_winner --stage vectorizer' },
    [pscustomobject]@{ ProcessId = 12; Name = 'python.exe'; CommandLine = 'py vectorizer_watch.ps1 manage.py score_winners_v2' },
    [pscustomobject]@{ ProcessId = 13; Name = 'python.exe'; CommandLine = 'py manage.py build_clusters_v2' },
    [pscustomobject]@{ ProcessId = 14; Name = 'node.exe'; CommandLine = 'node manage.py score_x' }
)
Check 'cuenta pesados' (@(Get-HeavyProcesses -Processes $procs -SelfPid 999).Count) 2
Check 'se excluye a si mismo (SelfPid)' (@(Get-HeavyProcesses -Processes $procs -SelfPid 10).Count) 1
Check 'sin procesos' (@(Get-HeavyProcesses -Processes @() -SelfPid 1).Count) 0
# --- decision (limites reales 50.5 / 58.5)
function D($run, $h, $c) { (Get-WatchDecision -Running $run -HeavyCount $h -CommitGB $c -StartBelowGB 50.5 -StopAboveGB 58.5 -HeavyDesc 'x').Action }
Check 'corre + pesado + memoria bien -> para' (D $true 1 40) 'stop'
Check 'corre + memoria alta -> para' (D $true 0 60) 'stop'
Check 'corre + todo bien -> nada' (D $true 0 45) 'none'
Check 'parado + pesado + memoria baja -> espera' (D $false 1 30) 'wait'
Check 'parado + memoria >= arranque -> espera' (D $false 0 50.5) 'wait'
Check 'parado + libre + memoria baja -> arranca' (D $false 0 40) 'start'
# --- humo con proceso falso
if ($Smoke) {
    $fake = Start-Process -FilePath 'py' -ArgumentList '-c', '"import time; time.sleep(60)  # manage.py score_winners_v2 --build cv2.9"' -PassThru -WindowStyle Hidden
    try {
        Start-Sleep -Seconds 3
        $all = Get-CimInstance Win32_Process -Filter "Name like 'py%'"
        $h = @(Get-HeavyProcesses -Processes $all -SelfPid $PID | Where-Object { $_.CommandLine -match 'time\.sleep\(60\)' })
        Write-Host ("humo: pesados falsos vistos = " + (($h | ForEach-Object { "$($_.ProcessId):$($_.Reason)" }) -join ', '))
        Check 'humo: el falso se detecta como pesado' ($h.Count -ge 1) 'True'
        Check 'humo: motivo' ($h[0].Reason) 'manage.py score_winners_v2'
        $d = Get-WatchDecision -Running $true -HeavyCount $h.Count -CommitGB 40 -StartBelowGB 50.5 -StopAboveGB 58.5 -HeavyDesc 'falso'
        Check 'humo: con el falso vivo y vectorizador corriendo -> para' $d.Action 'stop'
        $d = Get-WatchDecision -Running $false -HeavyCount $h.Count -CommitGB 40 -StartBelowGB 50.5 -StopAboveGB 58.5 -HeavyDesc 'falso'
        Check 'humo: con el falso vivo y parado -> no arranca' $d.Action 'wait'
    } finally {
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($fake.Id)" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Stop-Process -Id $fake.Id -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 1
    $after = @(Get-HeavyProcesses -Processes (Get-CimInstance Win32_Process -Filter "Name like 'py%'") -SelfPid $PID | Where-Object { $_.CommandLine -match 'time\.sleep\(60\)' })
    Check 'humo: el falso muerto ya no se ve' $after.Count 0
}
if ($fail) { Write-Host "$fail FALLOS"; exit 1 } else { Write-Host 'TODO PASS' }
