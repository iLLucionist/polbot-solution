<#
.SYNOPSIS
Rolls out the foundation of one environment (design §12.4).
.DESCRIPTION
Checks config/rbac/assignments.csv and writes the rows of this environment to
infra/.generated/assignments.json (design §12.3); with -GenerateOnly it stops
there. Then it checks the model settings in config/application.yaml, creates the
resource group when it is missing, deploys infra/foundation.bicep and writes its
outputs to .local/outputs.<env>.json. Where the builder rows apply, it ends with
a readiness check under the builder's own Entra token: it lists the Search
indexes and embeds one text, retrying while new roles propagate (design §7.2).
With -WhatIf it still writes assignments.json, changes nothing in Azure and shows
what foundation.bicep would change: changes, lines what-if cannot evaluate, and
known noise from config/whatif-noise.yaml, with one verdict at the end.
.PARAMETER Environment
The environment key, for example sandbox.
.PARAMETER GenerateOnly
Write assignments.json and stop: from C02 on, az bicep build and what-if of
foundation.bicep need that file (design §12.1).
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [switch] $GenerateOnly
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

# Check the roles and write the rows of this environment, also with -WhatIf: what-if needs
# the file. The keys are those foundation.bicep resolves from C02 on (design §12.3); keep
# both lists equal to it; a Pester test holds them against it. The role names come from
# the table in infra/modules/rbac.bicep.
$naming = Get-NamingConfig
$principalKeys = 'orchestrator-mi', 'builder'
$scopeKeys = 'search', 'foundry', 'audit-container', 'registry', 'storage-account', 'sources-container', 'key-vault'
$assignments = Export-AssignmentFile -Environment $Environment -PrincipalKeys $principalKeys -ScopeKeys $scopeKeys -Environments @($naming['environments'].Keys)
Write-Output "Wrote $assignments."
if ($GenerateOnly) { return }

# Read the environment: name, region and subscription of the group come from there.
# Check the model settings that foundation.bicep reads before Azure sees them.
$config = Get-EnvironmentConfig -Environment $Environment
$null = Get-ApplicationConfig
$group = $config['resourceGroup']
$target = '--resource-group', $group, '--subscription', $config['subscriptionId']

# Create the resource group when it is missing; with -WhatIf it must exist already.
if ($PSCmdlet.ShouldProcess($group, 'Create resource group if missing')) {
    $created = Initialize-ResourceGroup -Config $config
    Write-Output ($created ? "Created resource group $group in $($config['primaryRegion'])." : "Resource group $group exists.")
}

# Deploy foundation.bicep through the parameter file of the environment, which names
# the template (design §12.1), and write its outputs for the local tools (design §12.2).
$template = '--name', 'foundation', '--parameters', "$PSScriptRoot/../infra/environments/$Environment.foundation.bicepparam"
if ($PSCmdlet.ShouldProcess($group, 'Deploy foundation.bicep')) {
    $deployment = Invoke-Az -Arguments (@('deployment', 'group', 'create') + $target + $template)
    Write-Output "Deployed foundation.bicep: $($deployment.properties.provisioningState)."
    $outputs = Save-LocalOutput -Environment $Environment -Config $config -Deployment 'foundation' -Outputs $deployment.properties.outputs
    Write-Output "Wrote $outputs."

    # Check with the builder's token that Search and the embedding model answer, once the new
    # roles work (design §7.2, §14.1). Without the builder rows, as in a pipeline, there is no role to test.
    if (Test-BuilderAssignment -Path "$PSScriptRoot/../$assignments") {
        $values = ConvertFrom-DeploymentOutput -Outputs $deployment.properties.outputs
        $ready = Invoke-ReadinessCheck -SearchEndpoint $values['searchEndpoint'] -OpenAiEndpoint $values['foundryEndpoint'] -EmbeddingDeployment $values['embeddingDeploymentName']
        Write-Output "Ready: Search lists $($ready.IndexCount) index(es); the embedding model returns $($ready.VectorLength) numbers."
    }
    else {
        Write-Output 'Skipped the readiness check: the builder rows do not apply here.'
    }
}
else {
    # Show each change, what what-if cannot evaluate and the known noise, then one verdict (design §12.4).
    $knownNoise = Get-ConfigFile -Path 'whatif-noise.yaml'
    Invoke-WhatIf -Arguments ($target + $template) -Template 'foundation.bicep' -KnownNoise $knownNoise
}
