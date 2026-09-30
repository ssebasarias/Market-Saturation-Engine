# Lanza el flujo de MSE como procesos independientes de Windows (sobreviven al cierre de la sesión de Claude Code).
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/ops/flujo/iniciar.ps1 [-Solo scraper,loader,api,web,vigilante]
param([string[]]$Solo = @('scraper', 'loader', 'api', 'web', 'vigilante'))
$bash = 'C:\Program Files\Git\bin\bash.exe'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$mse = (Resolve-Path (Join-Path $here '..\..\..')).Path
foreach ($s in $Solo) {
  if ($s -eq 'vigilante') {
    $p = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $mse 'scripts\ops\vectorizer_watch.ps1'), '-StartBelowGB', '50.5', '-StopAboveGB', '58.5', '-IntervalSec', '120') -WorkingDirectory $mse
  } else {
    $p = Start-Process $bash -WindowStyle Hidden -PassThru -ArgumentList @((Join-Path $here "$s.sh").Replace('\', '/')) -WorkingDirectory $mse
  }
  "{0,-10} pid {1}" -f $s, $p.Id
}
