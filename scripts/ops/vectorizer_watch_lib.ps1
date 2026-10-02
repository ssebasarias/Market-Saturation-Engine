# Funciones puras del vigilante del vectorizador (sin efectos): las usa vectorizer_watch.ps1 y se prueban en
# vectorizer_watch.tests.ps1 sin pipeline real (H-650 / D-630, 2026-10-02).

# Scripts de scripts/ que son auxiliares del propio vectorizador (no cuentan como paso pesado).
$script:LightScripts = @('vectorizer_memory_probe')

function Get-HeavyReason {
    # Devuelve una cadena corta con el motivo si la linea de comandos es un paso pesado; $null si no lo es.
    # Regla por exclusion: `manage.py <cmd>` es pesado salvo `unified_product_winner --stage loader|vectorizer`
    # y `runserver`. Los `scripts/**/*.py` (informes, evaluaciones, bench, entrenos) tambien, salvo $LightScripts.
    param([string]$CommandLine)
    if (-not $CommandLine) { return $null }
    if ($CommandLine -match 'manage\.py"?\s+(?<cmd>[A-Za-z0-9_]+)') {
        $cmd = $Matches['cmd']
        if ($cmd -eq 'runserver') { return $null }
        if ($cmd -eq 'unified_product_winner' -and $CommandLine -match '--stage[=\s]+"?(loader|vectorizer)\b') { return $null }
        return "manage.py $cmd"
    }
    if ($CommandLine -match 'scripts[\\/]+(?:[\w\-]+[\\/]+)*(?<name>[\w\-]+)\.py\b') {
        $name = $Matches['name']
        if ($script:LightScripts -contains $name) { return $null }
        return "scripts/$name.py"
    }
    return $null
}

function Get-HeavyProcesses {
    # $Processes: objetos con ProcessId, Name y CommandLine (Win32_Process). Excluye al propio vigilante
    # ($SelfPid y cualquier linea de comandos que contenga vectorizer_watch) y a procesos que no son python.
    param($Processes, [int]$SelfPid = 0)
    foreach ($p in @($Processes)) {
        if ($p.ProcessId -eq $SelfPid) { continue }
        if ($p.Name -notmatch '^(python|pythonw|py)(\.exe)?$') { continue }
        if ($p.CommandLine -match 'vectorizer_watch') { continue }
        $why = Get-HeavyReason -CommandLine $p.CommandLine
        if ($why) { [pscustomobject]@{ ProcessId = $p.ProcessId; Reason = $why; CommandLine = $p.CommandLine } }
    }
}

function Get-WatchDecision {
    # Devuelve @{ Action = 'stop'|'start'|'wait'|'none'; Reason = '...' }
    param([bool]$Running, [int]$HeavyCount, [double]$CommitGB, [double]$StartBelowGB, [double]$StopAboveGB, [string]$HeavyDesc = '')
    if ($Running -and $HeavyCount -gt 0) { return @{ Action = 'stop'; Reason = "paso pesado vivo ($HeavyDesc)" } }
    if ($Running -and $CommitGB -gt $StopAboveGB) { return @{ Action = 'stop'; Reason = "commit $CommitGB GB > $StopAboveGB" } }
    if ($Running) { return @{ Action = 'none'; Reason = 'corriendo, sin pasos pesados y memoria bajo el limite' } }
    if ($HeavyCount -gt 0) { return @{ Action = 'wait'; Reason = "paso pesado vivo ($HeavyDesc)" } }
    if ($CommitGB -ge $StartBelowGB) { return @{ Action = 'wait'; Reason = "commit $CommitGB GB >= $StartBelowGB" } }
    return @{ Action = 'start'; Reason = "commit $CommitGB GB < $StartBelowGB, sin pasos pesados" }
}
