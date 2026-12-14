# deploy-rules.ps1 - local drop-in of agent rules into a work folder
# Usage:
#   .\deploy-rules.ps1 -Project D:\Work\proj-files -Domains bitrix [-GitPath D:\Work\proj-git]
#
# -Project  : folder the agent works in (PhpStorm remote-host download, new folder, or git checkout)
# -Domains  : which rule files to copy into .rules\
# -GitPath  : OPTIONAL - path to the real git checkout; written into AGENTS.md so the
#             agent mirrors final changes there into task branches and pushes
#
# If -Project has .git, rules are hidden via .git/info/exclude (never leaves local clone).
param(
    [Parameter(Mandatory=$true)][string]$Project,
    [Parameter(Mandatory=$true)][string[]]$Domains,
    [string]$GitPath
)

$Domains = $Domains -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }
$src = $PSScriptRoot
$rulesDir = Join-Path $Project '.rules'

New-Item -ItemType Directory -Force -Path $rulesDir | Out-Null

foreach ($d in $Domains) {
    $f = Join-Path $src "$d.md"
    if (!(Test-Path $f)) { Write-Warning "no $d.md - skipped"; continue }
    Copy-Item $f $rulesDir -Force
    Write-Output "copied -> .rules\$d.md"
}

# AGENTS.md: stub or pointer line
$agents = Join-Path $Project 'AGENTS.md'
$pointer = 'Agent rules: read the files in `.rules/` before working here.'
$gitNote = "Git checkout for this project: ``$GitPath``. This folder is a working copy (may be from a remote host). When changes are done, mirror them into the git checkout on a task branch (checkout -b <task>), commit, push - never commit anything here unless asked."
if (!(Test-Path $agents)) {
    $content = "# AGENTS.md`n`n$pointer`n"
    if ($GitPath) { $content += "`n$gitNote`n" }
    $content | Out-File -Encoding utf8 $agents
    Write-Output "created AGENTS.md stub"
} else {
    $raw = Get-Content $agents -Raw
    if ($raw -notmatch '\.rules/') { Add-Content $agents "`n$pointer`n"; Write-Output "appended pointer" }
    if ($GitPath -and $raw -notmatch [regex]::Escape($GitPath)) { Add-Content $agents "`n$gitNote`n"; Write-Output "appended git note" }
}

# exclude only if the working folder itself is a git checkout
$exclude = Join-Path $Project '.git\info\exclude'
if (Test-Path (Join-Path $Project '.git')) {
    New-Item -ItemType Directory -Force -Path (Split-Path $exclude) | Out-Null
    $ex = Get-Content $exclude -ErrorAction SilentlyContinue
    foreach ($p in @('.rules/', 'AGENTS.md')) {
        if ($ex -notcontains $p) { Add-Content $exclude $p; Write-Output "excluded: $p" }
    }
} else {
    Write-Output "no .git here - nothing to exclude (plain working folder)"
}
Write-Output "done."
