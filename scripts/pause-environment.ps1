<#
.SYNOPSIS
Stops the expensive parts of an environment: the Container App goes to zero replicas and Search Basic is deleted (design §12.4).
.DESCRIPTION
Prints what a pause changes, what stays and what it saves, then asks for a yes and
for the name of the environment; only then it sets minReplicas of the Container App
to 0 and deletes the Search service with its index. The registry, Storage, the
vault, Foundry and the bot stay. Resume with deploy.ps1, which creates Search again,
puts minReplicas back and rebuilds the index. A second pause changes nothing. With
-WhatIf it prints the plan and stops.
.PARAMETER Environment
The environment key, for example sandbox.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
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

# Read what the environment holds now and print what a pause would change.
$config = Get-EnvironmentConfig -Environment $Environment
$target = Get-PauseTarget -Environment $Environment -Config $config
$plan = Get-PausePlan -Target $target
Format-PausePlan -Plan $plan | Write-Output
if (-not ($plan.ScaleToZero -or $plan.DeleteSearch)) {
    Write-Output 'Nothing to pause.'
    return
}

# First approval: the yes of ShouldProcess; -WhatIf stops here.
if (-not $PSCmdlet.ShouldProcess($config['resourceGroup'], 'Pause as shown above')) {
    if ($WhatIfPreference) { return }
    throw 'The pause was not approved; nothing was changed.'
}

# Second approval: the name of the environment, typed.
$typed = Read-Host "Type the name of the environment ($Environment) to pause it"
if (-not (Test-PauseConfirmation -Typed $typed -Environment $Environment)) {
    throw "The typed name is not $Environment; nothing was changed."
}

# Pause: the Container App to zero replicas, then Search deleted.
Invoke-PausePlan -Plan $plan
Write-Output "Paused. Resume with: pwsh ./scripts/deploy.ps1 -Environment $Environment"
