<#
.SYNOPSIS
Builds the orchestrator image when its tag is new and rolls out the Container App of one environment (design §12.4).
.DESCRIPTION
The tag is the short commit hash of this repository; a working tree with changes
that are not committed gets a timestamp added, so it always builds. The build is
skipped when the registry that the foundation deployment reports already holds
the tag. With -ImageTag the script builds nothing and deploys that image, which
must be in the registry. It then deploys infra/app.bicep with the tag, once more
after a failure, writes the outputs to .local/outputs.<env>.json and ends with a
readiness check that calls no model: it waits until the newest revision is the
ready one that gets the traffic, then fails unless /health/ready at the address of
that revision answers 200. With
-WhatIf it builds nothing, changes nothing, runs no check and shows what app.bicep
would change, with one verdict at the end.
.PARAMETER Environment
The environment key, for example sandbox.
.PARAMETER ImageTag
Deploy this image from the registry instead of building one, as when promoting an image.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [string] $ImageTag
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

# Read the environment and the registry name from the foundation deployment. Check
# the keys of application.yaml that app.bicep reads before Azure sees them.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$config = Get-EnvironmentConfig -Environment $Environment
$null = Get-ApplicationConfig
$group = $config['resourceGroup']
$subscription = $config['subscriptionId']
$registry = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName'

# Work out the image: the given tag, or the tag of the commit this tree is on.
$tag = $ImageTag
if (-not $tag) {
    $commit = Get-GitCommit -Path $root
    $tag = Get-ImageTag -CommitHash $commit.Hash -IsDirty $commit.IsDirty -Now (Get-Date)
}
$image = "orchestrator:$tag"
$built = Test-ImageTag -Registry $registry -Subscription $subscription -Repository 'orchestrator' -Tag $tag

# Build in Azure only when the registry lacks the tag; a given tag must have been built.
# The context is the repository root: uv.lock is there. --no-logs makes az return the
# run as JSON; a failed run names the command for its logs.
if ($ImageTag -and -not $built) { throw "Registry $registry has no image $image; give the tag of an image that was built." }
if ($built) {
    Write-Output "Image $image is in $registry already; nothing to build."
}
elseif ($PSCmdlet.ShouldProcess("$registry/$image", 'Build image')) {
    $run = Invoke-Az -Arguments @(
        'acr', 'build', '--registry', $registry, '--subscription', $subscription,
        '--image', $image, '--file', "$root/apps/orchestrator/Dockerfile", '--no-logs', $root
    )
    Write-Output "Built $image in ${registry}: $($run.status)."
}

# Deploy app.bicep with that image, or with -WhatIf show what it would change. The
# parameter file of the environment names the template and reads the tag from
# IMAGE_TAG (design §12.1). One more try after a failure: the identity's pull role or
# Key Vault role can still be taking effect (design §12.4).
$env:IMAGE_TAG = $tag
$target = '--resource-group', $group, '--subscription', $subscription
$template = '--name', 'app', '--parameters', "$root/infra/environments/$Environment.app.bicepparam"
if ($PSCmdlet.ShouldProcess($group, 'Deploy app.bicep')) {
    $deployment = Invoke-Az -Arguments (@('deployment', 'group', 'create') + $target + $template) -Attempts 2 -DelaySeconds 60
    Write-Output "Deployed app.bicep with ${image}: $($deployment.properties.provisioningState)."
    $outputs = Save-LocalOutput -Environment $Environment -Config $config -Deployment 'app' -Outputs $deployment.properties.outputs
    Write-Output "Wrote $outputs."

    # Readiness check without a model call (design §14.1): first the newest revision,
    # for the old one answers the address until the new one is ready, then /health/ready
    # at the address of that revision; up to five minutes.
    $appId = Get-DeployedResourceId -OutputResources $deployment.properties.outputResources -ResourceType 'Microsoft.App/containerApps'
    $ready = Invoke-ContainerAppReadinessCheck -AppId $appId -ReadinessPath '/health/ready' -Attempts 20 -DelaySeconds 15
    Write-Output "Revision $($ready.Revision) gets the traffic and $($ready.Uri) answered 200."
}
else {
    # Show each change, what what-if cannot evaluate and the known noise, then one verdict (design §12.4).
    $knownNoise = Get-ConfigFile -Path 'whatif-noise.yaml'
    Invoke-WhatIf -Arguments ($target + $template) -Template 'app.bicep' -KnownNoise $knownNoise
}
