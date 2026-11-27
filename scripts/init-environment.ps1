<#
.SYNOPSIS
Creates or completes config/environments/<env>.yaml (design §12.4).
.DESCRIPTION
Looks up tenant, subscription and the builder's object ID with az, asks for the
choices that are still open, adds the start values of what Bicep and the app read
(Search SKU, index name, replicas, CPU, memory, log retention, the allowlist with
the builder), shows the result and writes it after confirmation.
Filled values stay unless -Force. Writes no secrets. Use -Confirm:$false to write
without the last question.
.PARAMETER Environment
The environment key from config/naming.yaml, for example sandbox.
.PARAMETER CorpusPath
Path to the corpus repository, relative to this repository.
.PARAMETER AlertEmail
Address for budget and error alerts; written as the list alertEmails.
.PARAMETER Force
Replace filled values with the looked-up values and new answers.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [string] $ResourceGroup,
    [string] $PrimaryRegion,
    [string] $AiRegion,
    [string] $SearchRegion,
    [string] $CorpusPath,
    [string] $AlertEmail,
    [switch] $Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
# Load the base with -WhatIf off: powershell-yaml creates aliases as it loads, which
# -WhatIf would only announce. No #Requires -Modules: with it, pwsh -File (7.7) ends
# with exit code 0 even after exit 1.
$whatIf = $WhatIfPreference
$WhatIfPreference = $false
Import-Module "$PSScriptRoot/lib/PolBot.psd1" -Force
$WhatIfPreference = $whatIf
trap { Write-ScriptError -Script $PSCommandPath -ErrorRecord $_; exit 1 }

# Read the naming rules, checked, and the current environment file, if there is one.
$root = Split-Path -Parent $PSScriptRoot
$naming = Get-NamingConfig
$proposals = $naming['regionProposals']
$path = "$root/config/environments/$Environment.yaml"
$existingYaml = (Test-Path $path) ? (Get-Content $path -Raw) : ''
$current = ($existingYaml | ConvertFrom-Yaml -Ordered) ?? [ordered]@{}

# Look up what az knows: tenant, subscription and the signed-in builder.
$account = az account show --query '{tenantId:tenantId, subscriptionId:id}' --output json | ConvertFrom-Json
$builder = az ad signed-in-user show --query '{id:id, mail:mail, upn:userPrincipalName}' --output json | ConvertFrom-Json

# Ask for the choices that are still open; the regions first, proposed by config/naming.yaml
# (design §12.2), and the group name follows the primary one (design §9).
$primary = Read-Choice -Question 'Primary region' -Proposal $proposals['primaryRegion'] -Given $PrimaryRegion -Current $current['primaryRegion'] -Force:$Force
$ai = Read-Choice -Question 'AI region' -Proposal $proposals['aiRegion'] -Given $AiRegion -Current $current['aiRegion'] -Force:$Force
$search = Read-Choice -Question 'Search region' -Proposal $proposals['searchRegion'] -Given $SearchRegion -Current $current['searchRegion'] -Force:$Force
$groupProposal = Get-ResourceGroupName -Naming $naming -Environment $Environment -Region $primary
$group = Read-Choice -Question 'Resource group' -Proposal $groupProposal -Given $ResourceGroup -Current $current['resourceGroup'] -Force:$Force
$corpus = Read-Choice -Question 'Corpus repository path' -Proposal '../polbot-source-corpus' -Given $CorpusPath -Current $current['corpusPath'] -Force:$Force
$emails = Read-Choice -Question 'Alert e-mail' -Proposal ($builder.mail ?? $builder.upn) -Given $AlertEmail -Current $current['alertEmails'] -Force:$Force

# Build the file content; botClientId and teamsAppId stay empty until teams app create (design §17, step 0).
# Then the start values of what Bicep and the app read, without asking (design §12.4).
$values = [ordered]@{
    tenantId        = $account.tenantId
    subscriptionId  = $account.subscriptionId
    resourceGroup   = $group
    builderObjectId = $builder.id
    primaryRegion   = $primary
    aiRegion        = $ai
    searchRegion    = $search
    corpusPath      = $corpus
    alertEmails     = @($emails)
    botClientId     = ''
    teamsAppId      = ''
}
$startValues = Get-EnvironmentStartValue -BuilderObjectId $builder.id
foreach ($key in $startValues.Keys) { $values[$key] = $startValues[$key] }
$yaml = ConvertTo-EnvironmentYaml -Current $current -Values $values -Force:$Force

# Stop when nothing changes, so a second run writes nothing.
if ($yaml -eq $existingYaml) {
    Write-Output "No changes to config/environments/$Environment.yaml."
    return
}

# Show everything and write only after confirmation.
Write-Output $yaml
if ($PSCmdlet.ShouldProcess("config/environments/$Environment.yaml", 'Write environment configuration')) {
    New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force | Out-Null
    Set-Content -Path $path -Value $yaml -NoNewline
}
