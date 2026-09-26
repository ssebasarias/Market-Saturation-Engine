# Muestrea cada 5 s la memoria (privada y de trabajo) de los python.exe cuyo comando contiene -Pattern y la memoria
# comprometida libre del equipo; escribe los máximos en -Out. Así se midieron los picos de H-279
# (docs/evidencia/refresco/memoria-pasos.txt). Termina cuando el proceso vigilado desaparece o vence -Seconds.
#
# Uso (PowerShell, en segundo plano mientras corre el paso):
#   powershell -NoProfile -File .claude/skills/mse-refresco/scripts/memwatch.ps1 -Pattern build_candidate_pairs `
#       -Out raw_data/logs/refresco-mem-pares.log -Seconds 7200
#
# Ojo (memoria de sesión 2026-09-25): un bucle que busca un patrón en las líneas de comando de Win32_Process se
# encuentra a sí mismo si no filtra por nombre o excluye $PID. Aquí se filtra por Name='python.exe' y se excluye $PID.
param([string]$Pattern, [string]$Out, [int]$Seconds = 7200)
$end = (Get-Date).AddSeconds($Seconds)
$maxPriv = 0; $maxWs = 0; $seen = $false; $gone = 0
while ((Get-Date) -lt $end) {
  $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like "*$Pattern*" }
  if ($procs) {
    $seen = $true; $gone = 0
    foreach ($p in $procs) {
      $gp = Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue
      if ($gp) {
        if ($gp.PrivateMemorySize64 -gt $maxPriv) { $maxPriv = $gp.PrivateMemorySize64 }
        if ($gp.WorkingSet64 -gt $maxWs) { $maxWs = $gp.WorkingSet64 }
      }
    }
    $os = Get-CimInstance Win32_OperatingSystem
    "{0} priv_max_GB={1:N2} ws_max_GB={2:N2} commit_libre_GB={3:N2} ram_libre_GB={4:N2}" -f (Get-Date -Format HH:mm:ss), ($maxPriv/1GB), ($maxWs/1GB), ($os.FreeVirtualMemory/1MB), ($os.FreePhysicalMemory/1MB) | Out-File -FilePath $Out -Append -Encoding utf8
  } elseif ($seen) { $gone++; if ($gone -ge 3) { break } }
  Start-Sleep -Seconds 5
}
"FIN priv_max_GB={0:N2} ws_max_GB={1:N2}" -f ($maxPriv/1GB), ($maxWs/1GB) | Out-File -FilePath $Out -Append -Encoding utf8
