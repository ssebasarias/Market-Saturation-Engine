# Guardia de memoria comprometida durante la fase del juez de build_clusters_v2 (copia de refresco-cv2.8, agente-refresco-cv29).
# Cada 5 s: si la memoria comprometida libre baja de -MinFreeGB, descarga qwen3:8b (keep_alive 0) para no agotar
# el límite de commit del equipo (61 GB, pagefile ya en su máximo automático). Registra el mínimo por minuto.
# Termina cuando el log del build dice «[juez] N pares texto» (fin de la fase) o «### END».
param([string]$Log, [string]$Out, [double]$MinFreeGB = 1.0)
$unloads = 0; $minFree = 999.0; $lastMin = ""
while ($true) {
  $txt = Get-Content $Log -Raw -ErrorAction SilentlyContinue
  if ($txt -match '\] \[juez\] \d+ pares texto' -or $txt -match '### END') {
    "{0} fin de la fase del juez; guardia termina (descargas={1}, minimo libre={2:N2} GB)" -f (Get-Date -Format HH:mm:ss), $unloads, $minFree | Out-File $Out -Append -Encoding utf8
    break
  }
  $os = Get-CimInstance Win32_OperatingSystem
  $free = $os.FreeVirtualMemory / 1MB
  if ($free -lt $minFree) { $minFree = $free }
  $m = Get-Date -Format HH:mm
  if ($m -ne $lastMin) {
    $ls = Get-Process -Name llama-server -ErrorAction SilentlyContinue | Measure-Object -Property PrivateMemorySize64 -Sum
    $bp = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*build_clusters_v2*' } | ForEach-Object { (Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue).PrivateMemorySize64 } | Measure-Object -Sum
    "{0} commit_libre_GB={1:N2} min={2:N2} llama_priv_GB={3:N2} build_priv_GB={4:N2}" -f (Get-Date -Format HH:mm:ss), $free, $minFree, ($ls.Sum / 1GB), ($bp.Sum / 1GB) | Out-File $Out -Append -Encoding utf8
    $lastMin = $m
  }
  if ($free -lt $MinFreeGB) {
    try { Invoke-RestMethod -Uri http://localhost:11434/api/generate -Method Post -Body '{"model":"qwen3:8b","keep_alive":0}' -ContentType 'application/json' -TimeoutSec 30 | Out-Null } catch {}
    $unloads++
    "{0} commit libre {1:N2} GB < {2}: qwen3:8b descargado (n={3})" -f (Get-Date -Format HH:mm:ss), $free, $MinFreeGB, $unloads | Out-File $Out -Append -Encoding utf8
    Start-Sleep -Seconds 20
  }
  Start-Sleep -Seconds 5
}
