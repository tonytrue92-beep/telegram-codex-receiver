[CmdletBinding()]
param(
    [ValidateSet("prepare", "doctor", "pair", "activate", "status", "deactivate")]
    [string]$Command = "prepare"
)

$ErrorActionPreference = "Stop"
$Installer = Join-Path $PSScriptRoot "install.py"

if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $Installer $Command
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $Installer $Command
} else {
    throw "Python 3.10+ was not found. Install Python and enable the py launcher or PATH."
}

exit $LASTEXITCODE
