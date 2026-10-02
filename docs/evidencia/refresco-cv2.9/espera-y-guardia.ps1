# Espera y guardia de memoria comprometida para un paso pesado del refresco (agente-refresco-cv28, fase B de cv2.8).
# Modo espera (-Wait): muestrea cada 30 s y termina cuando la memoria comprometida usada baja de -MaxUsedGB (o vence
# -Seconds, con código 1). Modo guardia (-Guard): mientras exista un python.exe cuyo comando contiene -Pattern, si la
# memoria comprometida libre baja de -MinFreeGB termina ESE proceso (el propio paso, nunca procesos ajenos) para que el
# límite de commit del equipo no haga fallar a otros procesos; registra todo en -Out.
param([string]$Out, [switch]$Wait, [double]$MaxUsedGB = 50, [int]$Seconds = 7200,
      [switch]$Guard, [string]$Pattern = "", [double]$MinFreeGB = 1.0)
$end = (Get-Date).AddSeconds($Seconds)
if ($Wait) {
  # tres lecturas seguidas (90 s) bajo el umbral: la pausa de 30 s entre rondas del vectorizador no cuenta
  $ok = 0
  while ((Get-Date) -lt $end) {
    $os = Get-CimInstance Win32_OperatingSystem
    $used = ($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1MB
    if ($used -lt $MaxUsedGB) { $ok++ } else { $ok = 0 }
    "{0} espera commit_usado_GB={1:N2} (umbral {2}, seguidas {3}/3)" -f (Get-Date -Format HH:mm:ss), $used, $MaxUsedGB, $ok | Out-File $Out -Append -Encoding utf8
    if ($ok -ge 3) { exit 0 }
    Start-Sleep -Seconds 30
  }
  exit 1
}
if ($Guard) {
  $seen = $false; $minFree = 999.0; $lastMin = ""
  while ((Get-Date) -lt $end) {
    $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like "*$Pattern*" }
    if (-not $procs) { if ($seen) { break } else { Start-Sleep -Seconds 5; continue } }
    $seen = $true
    $os = Get-CimInstance Win32_OperatingSystem
    $free = $os.FreeVirtualMemory / 1MB
    if ($free -lt $minFree) { $minFree = $free }
    $m = Get-Date -Format HH:mm
    if ($m -ne $lastMin) { "{0} guardia commit_libre_GB={1:N2} min={2:N2}" -f (Get-Date -Format HH:mm:ss), $free, $minFree | Out-File $Out -Append -Encoding utf8; $lastMin = $m }
    if ($free -lt $MinFreeGB) {
      foreach ($p in $procs) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
      "{0} commit libre {1:N2} GB < {2}: paso '{3}' terminado por la guardia" -f (Get-Date -Format HH:mm:ss), $free, $MinFreeGB, $Pattern | Out-File $Out -Append -Encoding utf8
      break
    }
    Start-Sleep -Seconds 5
  }
  "{0} guardia termina (minimo libre {1:N2} GB)" -f (Get-Date -Format HH:mm:ss), $minFree | Out-File $Out -Append -Encoding utf8
}
