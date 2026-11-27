#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Rolls out the foundation of one environment (design §12.4).
.DESCRIPTION
First version (C00, N-06): creates the resource group when it is missing and
does nothing when it exists. Unit B adds foundation.bicep.
.PARAMETER Environment
The environment key, for example sandbox.
#>
[CmdletBinding()]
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

# Create the resource group only when it is missing, so a second run changes nothing.
if (Invoke-Az -Arguments 'group', 'exists', '--name', $group, '--subscription', $subscription) {
    Write-Output "Resource group $group exists; nothing to do."
}
else {
    $created = Invoke-Az -Arguments 'group', 'create', '--name', $group, '--location', $config['primaryRegion'], '--subscription', $subscription
    Write-Output "Created resource group $group in $($created.location)."
}
