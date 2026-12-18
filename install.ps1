<#
.SYNOPSIS
  Install the paper-orchestra Copilot skill (Windows).
.EXAMPLE
  .\install.ps1 -Scope Personal
  .\install.ps1 -Scope Project -Target C:\path\to\repo -Companions
.NOTES
  Existing installs are backed up with a timestamp; the learning store is
  preserved across reinstalls. No network, no admin rights needed.
#>
param(
  [ValidateSet('Personal','Project')] [string]$Scope = 'Personal',
  [string]$Target = '',
  [switch]$Companions
)
$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcSkill = Join-Path $ScriptDir '.github\skills\paper-orchestra'
if (-not (Test-Path (Join-Path $SrcSkill 'SKILL.md'))) {
  throw "skill source not found at $SrcSkill"
}
if ($Scope -eq 'Personal') {
  $DestParent = Join-Path $HOME '.copilot\skills'
} else {
  if (-not $Target) { throw '-Target is required for Project scope' }
  $DestParent = Join-Path $Target '.github\skills'
}
$Dest = Join-Path $DestParent 'paper-orchestra'
New-Item -ItemType Directory -Force -Path $DestParent | Out-Null
# Refuse to install onto the source tree itself.
$DestFull = [System.IO.Path]::GetFullPath($Dest)
$SrcFull = [System.IO.Path]::GetFullPath($SrcSkill)
if ($DestFull -eq $SrcFull) {
  throw 'target resolves to the source skill directory; choose another -Target'
}
$Preserve = Join-Path ([System.IO.Path]::GetTempPath()) ("po-learning-" + [guid]::NewGuid().ToString('N'))
$HasPreserve = $false
if (Test-Path $Dest) {
  if (Test-Path (Join-Path $Dest 'learning')) {
    Copy-Item -Recurse -Force (Join-Path $Dest 'learning') $Preserve
    $HasPreserve = $true
  }
  $Backup = "$Dest.backup-$(Get-Date -Format 'yyyyMMddHHmmss')"
  $n = 2
  while (Test-Path $Backup) { $Backup = "$Dest.backup-$(Get-Date -Format 'yyyyMMddHHmmss')-$n"; $n++ }
  Move-Item $Dest $Backup
  Write-Host "backed up existing install to $Backup"
}
Copy-Item -Recurse -Force $SrcSkill $Dest
if ($HasPreserve) {
  Remove-Item -Recurse -Force (Join-Path $Dest 'learning')
  Move-Item $Preserve (Join-Path $Dest 'learning')
  Write-Host 'preserved your existing learning store'
}
$NameField = (Select-String -Path (Join-Path $Dest 'SKILL.md') -Pattern '^name:\s*(\S+)' |
  Select-Object -First 1).Matches[0].Groups[1].Value
if ($NameField -ne 'paper-orchestra') {
  throw "SKILL.md name ($NameField) does not match directory (paper-orchestra); Copilot would not load it"
}
if ($Companions) {
  if ($Scope -ne 'Project') {
    Write-Host 'note: companions install only at project scope; skipped'
  } else {
    foreach ($d in @('agents','prompts','instructions')) {
      $destDir = Join-Path $Target ".github\$d"
      New-Item -ItemType Directory -Force -Path $destDir | Out-Null
      foreach ($f in Get-ChildItem (Join-Path $ScriptDir ".github\$d") -File) {
        $destFile = Join-Path $destDir $f.Name
        if ((Test-Path $destFile) -and ((Get-FileHash $f.FullName).Hash -ne (Get-FileHash $destFile).Hash)) {
          Copy-Item $destFile "$destFile.backup-$(Get-Date -Format 'yyyyMMddHHmmss')"
          Write-Host "backed up customized companion: $destFile"
        }
      }
      Copy-Item -Recurse -Force (Join-Path $ScriptDir ".github\$d\*") $destDir
    }
    $instr = Join-Path $Target '.github\muse-instructions.md'
    if (-not (Test-Path $instr)) {
      Copy-Item (Join-Path $ScriptDir '.github\muse-instructions.md') $instr
    } else {
      Write-Host 'note: kept existing .github\muse-instructions.md (merge manually if wanted)'
    }
    Write-Host "companions installed under $Target\.github\"
  }
}
Write-Host "installed: $Dest"
Write-Host "verify in Copilot: ask 'Use the paper-orchestra skill to scaffold a paper project' or invoke /paper-orchestra"
$Python = $null
if (Get-Command python -ErrorAction SilentlyContinue) { $Python = 'python' }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $Python = 'py' }
if ($Python) {
  & $Python (Join-Path $Dest 'evals\run_evals.py')
  if ($LASTEXITCODE -ne 0) { Write-Warning 'eval checks reported issues; inspect before use' }
} else {
  Write-Warning 'Python not found; install Python 3.9+ to run the skill validators'
}
