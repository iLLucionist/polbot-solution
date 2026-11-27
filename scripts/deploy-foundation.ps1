#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Rolls out the foundation of one environment (design §12.4).
.DESCRIPTION
First version (C00, N-06): creates the resource group when it is missing, then
deploys infra/foundation.bicep. With -WhatIf it changes nothing and shows what
foundation.bicep would change. C01 adds the roles from the CSV and the outputs.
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

# Deploy foundation.bicep, or with -WhatIf show what it would change.
$template = '--name', 'foundation', '--template-file', "$PSScriptRoot/../infra/foundation.bicep"
if ($PSCmdlet.ShouldProcess($group, 'Deploy foundation.bicep')) {
    $deployment = Invoke-Az -Arguments (@('deployment', 'group', 'create') + $target + $template)
    Write-Output "Deployed foundation.bicep: $($deployment.properties.provisioningState)."
}
else {
    Invoke-Az -Text -Arguments (@('deployment', 'group', 'what-if') + $target + $template)
}
