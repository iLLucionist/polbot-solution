#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Rolls out the foundation of one environment (design §12.4).
.DESCRIPTION
First version (C00, N-06): creates the resource group when it is missing, then
deploys infra/foundation.bicep. With -WhatIf it changes nothing and shows what
foundation.bicep would change: changes, lines what-if cannot evaluate, and known
noise from config/whatif-noise.yaml, with one verdict at the end.
C01 adds the roles from the CSV and the outputs.
.PARAMETER Environment
The environment key, for example sandbox.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Import-Module "$PSScriptRoot/lib/PolBot.psm1" -Force

# Read the environment: name, region and subscription of the group come from there.
$config = Get-EnvironmentConfig -Environment $Environment
$group = $config['resourceGroup']
$subscription = $config['subscriptionId']
$target = '--resource-group', $group, '--subscription', $subscription

# Create the resource group when it is missing; with -WhatIf it must exist already.
if ($PSCmdlet.ShouldProcess($group, 'Create resource group if missing')) {
    $created = Initialize-ResourceGroup -Config $config
    Write-Output ($created ? "Created resource group $group in $($config['primaryRegion'])." : "Resource group $group exists.")
}

# Deploy foundation.bicep through the parameter file of the environment, which names
# the template (design §12.1), or with -WhatIf show what it would change.
$template = '--name', 'foundation', '--parameters', "$PSScriptRoot/../infra/environments/$Environment.foundation.bicepparam"
if ($PSCmdlet.ShouldProcess($group, 'Deploy foundation.bicep')) {
    $deployment = Invoke-Az -Arguments (@('deployment', 'group', 'create') + $target + $template)
    Write-Output "Deployed foundation.bicep: $($deployment.properties.provisioningState)."
}
else {
    # Split the what-if into changes, what it cannot evaluate and known noise (design §12.4).
    $knownNoise = Get-Content "$PSScriptRoot/../config/whatif-noise.yaml" -Raw | ConvertFrom-Yaml
    $whatIf = Invoke-Az -Arguments (@('deployment', 'group', 'what-if', '--no-pretty-print') + $target + $template)
    $summary = Get-WhatIfSummary -Changes $whatIf.changes -KnownNoise $knownNoise

    # Show each line, then one verdict that promises no more than what-if knows.
    $summary.Changes | ForEach-Object { "  change   $_" }
    $summary.Unknown | ForEach-Object { "  unknown  $_" }
    $summary.Ignored | ForEach-Object { "  ignored  $_" }
    Write-Output (Format-WhatIfVerdict -Template 'foundation.bicep' -Summary $summary)
}
