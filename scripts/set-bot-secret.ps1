<#
.SYNOPSIS
Stores the bot client secret in the Key Vault of one environment, from .env or from another vault (design §4.1, §12.4).
.DESCRIPTION
Reads CLIENT_SECRET from .env in the repository root, where teams app create or
teams app auth secret create wrote it, and stores it as a new version under the
name from config/naming.yaml, in the vault that the foundation deployment reports.
Prints the ID of the secret, never the value, and deletes .env once the vault
holds the secret: the vault is its only place (design §4.1). With -WhatIf it reads
the file, stores nothing and deletes nothing. The builder needs Key Vault Secrets
Officer on the vault. The first call on the vault is tried up to five times, a
minute apart: right after deploy-foundation.ps1 that role can still be taking effect.

With -FromVault the secret comes from another vault instead: the one this
environment had before its vault got a new name (design §12.4, "Een vault
vervangen"). No .env is read or deleted, and the builder needs the role on both
vaults. With -WhatIf nothing is read or stored.
.PARAMETER Environment
The environment key, for example sandbox.
.PARAMETER FromVault
The name of the vault to copy the secret from; without it the secret comes from .env.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [string] $FromVault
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

# Read the environment, the vault from the foundation deployment and the secret name from the naming rules.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$config = Get-EnvironmentConfig -Environment $Environment
$vault = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'keyVaultName'
$name = (Get-NamingConfig)['secretNames']['botClientSecret']

# The builder's role on the target vault can still be taking effect (design §12.4, "Een vault vervangen", step 3).
$retry = @{ Attempts = 5; DelaySeconds = 60 }

# From another vault: copy the secret and stop; there is no file in this case.
if ($FromVault) {
    if ($FromVault -eq $vault) { throw "-FromVault names the vault of this environment ($vault); give the vault that is being replaced." }
    if ($PSCmdlet.ShouldProcess("$vault/$name", "Copy bot secret from $FromVault")) {
        $id = Copy-VaultSecret -Subscription $config['subscriptionId'] -SourceVault $FromVault -TargetVault $vault -Name $name @retry
        Write-Output "$name is in ${vault}: $id"
    }
    return
}

# Take the secret from the file the Teams CLI wrote.
$secret = Get-EnvFileValue -Lines (Get-Content "$root/.env") -Name 'CLIENT_SECRET'

# Store it. --value=... as one argument: az reads a value that starts with a dash as an option otherwise.
# A failed az call throws, so the file stays until the secret is stored.
if ($PSCmdlet.ShouldProcess("$vault/$name", 'Store bot secret')) {
    $id = Invoke-Az -Arguments @(
        'keyvault', 'secret', 'set', '--vault-name', $vault, '--subscription', $config['subscriptionId'],
        '--name', $name, "--value=$secret", '--query', 'id'
    ) @retry
    Write-Output "Stored $name in ${vault}: $id"

    # The vault holds it now: the file with the secret goes. -Force: a dot file counts as hidden.
    Remove-Item "$root/.env" -Force
    Write-Output 'Deleted .env.'
}
