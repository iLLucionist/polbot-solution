#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Builds the orchestrator image and rolls out the Container App of one environment (design §12.4).
.DESCRIPTION
First version (C00, N-06): builds the image with az acr build under the given tag,
in the registry that the foundation deployment reports, then deploys
infra/app.bicep with that tag. With -WhatIf it builds nothing, changes nothing and
shows what app.bicep would change, with one verdict at the end.
C01 adds the tag from the commit, skipping a build that exists, and the retry.
.PARAMETER Environment
The environment key, for example sandbox.
.PARAMETER ImageTag
The tag of the image, for example the short commit hash.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [Parameter(Mandatory)] [string] $ImageTag
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Import-Module "$PSScriptRoot/lib/PolBot.psm1" -Force

# Read the environment and the registry name from the foundation deployment.
$config = Get-EnvironmentConfig -Environment $Environment
$group = $config['resourceGroup']
$subscription = $config['subscriptionId']
$registry = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName'

# Build the image in Azure, with the repository root as context: uv.lock is there.
# --no-logs makes az return the run as JSON; a failed run names the command for its logs.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$image = "orchestrator:$ImageTag"
if ($PSCmdlet.ShouldProcess("$registry/$image", 'Build image')) {
    $run = Invoke-Az -Arguments @(
        'acr', 'build', '--registry', $registry, '--subscription', $subscription,
        '--image', $image, '--file', "$root/apps/orchestrator/Dockerfile", '--no-logs', $root
    )
    Write-Output "Built $image in ${registry}: $($run.status)."
}

# Deploy app.bicep with that image, or with -WhatIf show what it would change. The
# parameter file of the environment names the template and reads the tag from
# IMAGE_TAG (design §12.1).
$env:IMAGE_TAG = $ImageTag
$target = '--resource-group', $group, '--subscription', $subscription
$template = '--name', 'app', '--parameters', "$root/infra/environments/$Environment.app.bicepparam"
if ($PSCmdlet.ShouldProcess($group, 'Deploy app.bicep')) {
    $deployment = Invoke-Az -Arguments (@('deployment', 'group', 'create') + $target + $template)
    Write-Output "Deployed app.bicep: $($deployment.properties.provisioningState)."
    Write-Output "Liveness: https://$($deployment.properties.outputs.fqdn.value)/health/live"
}
else {
    # Split the what-if into changes, what it cannot evaluate and known noise (design §12.4).
    $knownNoise = Get-Content "$root/config/whatif-noise.yaml" -Raw | ConvertFrom-Yaml
    $whatIf = Invoke-Az -Arguments (@('deployment', 'group', 'what-if', '--no-pretty-print') + $target + $template)
    $summary = Get-WhatIfSummary -Changes $whatIf.changes -KnownNoise $knownNoise

    # Show each line, then one verdict that promises no more than what-if knows.
    $summary.Changes | ForEach-Object { "  change   $_" }
    $summary.Unknown | ForEach-Object { "  unknown  $_" }
    $summary.Ignored | ForEach-Object { "  ignored  $_" }
    Write-Output (Format-WhatIfVerdict -Template 'app.bicep' -Summary $summary)
}
