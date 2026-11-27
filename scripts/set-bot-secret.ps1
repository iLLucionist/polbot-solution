#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Stores the bot client secret from .env in the Key Vault of one environment (design §4.1, §12.4).
.DESCRIPTION
Reads CLIENT_SECRET from .env in the repository root, where teams app create or
teams app auth secret create wrote it, and stores it as a new version under the
name from config/naming.yaml, in the vault that the foundation deployment reports.
Prints the ID of the secret, never the value, and deletes .env once the vault
holds the secret: the vault is its only place (design §4.1). With -WhatIf it reads
the file, stores nothing and deletes nothing. The builder needs Key Vault Secrets
Officer on the vault.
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

# Read the environment, the vault from the foundation deployment and the secret name from the naming rules.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$config = Get-EnvironmentConfig -Environment $Environment
$vault = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'keyVaultName'
$name = (Get-Content "$root/config/naming.yaml" -Raw | ConvertFrom-Yaml)['secretNames']['botClientSecret']

# Take the secret from the file the Teams CLI wrote.
$secret = Get-EnvFileValue -Lines (Get-Content "$root/.env") -Name 'CLIENT_SECRET'

# Store it. --value=... as one argument: az reads a value that starts with a dash as an option otherwise.
# A failed az call throws, so the file stays until the secret is stored.
if ($PSCmdlet.ShouldProcess("$vault/$name", 'Store bot secret')) {
    $id = Invoke-Az -Arguments @(
        'keyvault', 'secret', 'set', '--vault-name', $vault, '--subscription', $config['subscriptionId'],
        '--name', $name, "--value=$secret", '--query', 'id'
    )
    Write-Output "Stored $name in ${vault}: $id"

    # The vault holds it now: the file with the secret goes. -Force: a dot file counts as hidden.
    Remove-Item "$root/.env" -Force
    Write-Output 'Deleted .env.'
}
