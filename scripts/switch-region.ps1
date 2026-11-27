#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Moves an environment to another primary region (N-07).
.DESCRIPTION
Each step asks for confirmation, in this order: write the new regions and resource
group name to config/environments/<env>.yaml; create the new group; show the
what-if of the foundation, then deploy it; delete the old group. The old group goes
last, so a failure or a "no" leaves the old environment standing. A PBI that adds
resources or data in a region extends this script (docs/backlog/README.md).
.PARAMETER Environment
The environment key, for example sandbox.
.PARAMETER PrimaryRegion
The new region of the app and its resources; it needs a code in config/naming.yaml.
.PARAMETER AiRegion
New region of the models; empty keeps the current one.
.PARAMETER SearchRegion
New region of Search; empty keeps the current one.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [Parameter(Mandatory)] [string] $PrimaryRegion,
    [string] $AiRegion,
    [string] $SearchRegion
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Import-Module "$PSScriptRoot/lib/PolBot.psm1" -Force
Import-Module "$PSScriptRoot/lib/InitEnvironment.psm1" -Force

# Work out the new regions and group name from the current file and the naming rules.
$naming = Get-Content "$PSScriptRoot/../config/naming.yaml" -Raw | ConvertFrom-Yaml
$current = Get-EnvironmentConfig -Environment $Environment
$values = Get-RegionConfig -Naming $naming -Environment $Environment -Current $current -PrimaryRegion $PrimaryRegion -AiRegion $AiRegion -SearchRegion $SearchRegion
$oldGroup = $current['resourceGroup']
$newGroup = $values['resourceGroup']

# Show the change and write it to the environment file.
foreach ($key in $values.Keys) { Write-Output "${key}: $($current[$key]) -> $($values[$key])" }
if (-not $PSCmdlet.ShouldProcess("config/environments/$Environment.yaml", 'Write the new regions and resource group')) { return }
$yaml = ConvertTo-EnvironmentYaml -Current $current -Values $values -Force
Set-Content -Path "$PSScriptRoot/../config/environments/$Environment.yaml" -Value $yaml -NoNewline
$config = Get-EnvironmentConfig -Environment $Environment

# Create the new group, so the what-if of the foundation has a group to compare with.
if (-not $PSCmdlet.ShouldProcess($newGroup, "Create resource group in $PrimaryRegion if missing")) { return }
$null = Initialize-ResourceGroup -Config $config

# Show what the foundation would create, then deploy it.
& "$PSScriptRoot/deploy-foundation.ps1" -Environment $Environment -WhatIf
if (-not $PSCmdlet.ShouldProcess($newGroup, 'Deploy the foundation shown above')) { return }
& "$PSScriptRoot/deploy-foundation.ps1" -Environment $Environment -Confirm:$false

# Delete the old group last; there is nothing to delete when the name did not change.
$old = '--name', $oldGroup, '--subscription', $current['subscriptionId']
if ($oldGroup -eq $newGroup -or -not (Invoke-Az -Arguments (@('group', 'exists') + $old))) { return }
if ($PSCmdlet.ShouldProcess($oldGroup, 'Delete resource group and everything in it')) {
    $null = Invoke-Az -Arguments (@('group', 'delete') + $old + @('--yes'))
    Write-Output "Deleted resource group $oldGroup."
}
else {
    Write-Output "Kept resource group $oldGroup; delete it with: az group delete --name $oldGroup"
}
