<#
.SYNOPSIS
Rolls out one environment: the deploy steps in order (design §12.4).
.DESCRIPTION
Runs deploy-foundation.ps1, deploy-app.ps1, publish-sources.ps1 and
build-corpus.ps1 for the same environment, in that order, and stops at the first
step that fails. Every step can run alone and twice, so a second run at the same
commits changes nothing; build-corpus.ps1 rebuilds the index with the same
content. With -WhatIf every step only shows what it would change.
.PARAMETER Environment
The environment key, for example sandbox.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Load the base with -WhatIf off: powershell-yaml creates aliases as it loads, which
# -WhatIf would only announce. No #Requires -Modules: with it, pwsh -File (7.7) ends
# with exit code 0 even after exit 1.
$whatIf = $WhatIfPreference
$WhatIfPreference = $false
Import-Module "$PSScriptRoot/lib/PolBot.psd1" -Force
$WhatIfPreference = $whatIf
trap { Write-ScriptError -Script $PSCommandPath -ErrorRecord $_; exit 1 }

# Each step prints its own error line and exits with 1, which sets $? to false here.
foreach ($step in 'deploy-foundation.ps1', 'deploy-app.ps1', 'publish-sources.ps1', 'build-corpus.ps1') {
    & "$PSScriptRoot/$step" -Environment $Environment -WhatIf:$WhatIfPreference
    if (-not $?) { exit 1 }
}
