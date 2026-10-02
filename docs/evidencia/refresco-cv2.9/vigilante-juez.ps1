# Vigilante del juez (skill mse-refresco §3, D-341; agente-refresco-cv29): cuando el log del build dice
# «[juez] N pares texto» (fin de la fase del juez) o «### END», descarga qwen3:8b (keep_alive 0) y lo anota.
param([string]$Log, [string]$Out)
while ($true) {
  $txt = Get-Content $Log -Raw -ErrorAction SilentlyContinue
  if ($txt -match '\] \[juez\] \d+ pares texto' -or $txt -match '### END') { break }
  Start-Sleep -Seconds 10
}
try { $r = Invoke-RestMethod -Uri http://localhost:11434/api/generate -Method Post -Body '{"model":"qwen3:8b","keep_alive":0}' -ContentType 'application/json' -TimeoutSec 60; $d = $r.done_reason } catch { $d = "error: $_" }
"{0} fin de la fase del juez: qwen3:8b descargado ({1})" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $d | Out-File $Out -Append -Encoding utf8
