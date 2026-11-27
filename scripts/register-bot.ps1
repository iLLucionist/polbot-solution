#Requires -Modules powershell-yaml

<#
.SYNOPSIS
Registers the bot of one environment and limits it to 1:1 chats (design §4.1, §17 step 0).
.DESCRIPTION
Once per environment, after the first rollout of the app, with teams login and az
login done. While the environment has no botClientId, teams app create --azure
makes the single-tenant app registration with its client secret, the Azure Bot
resource and the Teams app, with the address of the Container App as messaging
endpoint. The CLI writes the credentials to .env in the repository root; this
script writes botClientId and teamsAppId to config/environments/<env>.yaml and
prints no secret. Every run then sets the bot scope of the Teams app to personal,
so a second run registers nothing and changes nothing.
Next: set-bot-secret.ps1, commit the environment file, deploy-app.ps1.
.PARAMETER Environment
The environment key, for example sandbox.
.PARAMETER Name
The name of the bot and of the Teams app, for example PolBot.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment,
    [Parameter(Mandatory)] [string] $Name
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Import-Module "$PSScriptRoot/lib/PolBot.psm1" -Force
Import-Module "$PSScriptRoot/lib/InitEnvironment.psm1" -Force

# Read the environment: it says whether the bot exists, and gets the new IDs below.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$config = Get-EnvironmentConfig -Environment $Environment
$teamsAppId = $config['teamsAppId']

# Register once: a second teams app create would make a second app registration and bot.
if ($config['botClientId']) {
    Write-Output "Bot $($config['botClientId']) is registered already; nothing created."
}
elseif ($PSCmdlet.ShouldProcess($config['resourceGroup'], "Register bot $Name")) {
    # The messaging endpoint is the address of the Container App, from the app deployment.
    $fqdn = Get-DeploymentOutput -Config $config -Deployment 'app' -Name 'fqdn'
    $app = Invoke-TeamsCli -Arguments @(
        'app', 'create', '--azure', '--subscription', $config['subscriptionId'],
        '--resource-group', $config['resourceGroup'], '--sign-in-audience', 'myOrg',
        '--name', $Name, '--endpoint', "https://$fqdn/api/messages", '--env', "$root/.env"
    )

    # Write the IDs down at once: they are the only trace of the registration in this repository.
    $ids = [ordered]@{ botClientId = $app.botId; teamsAppId = $app.teamsAppId }
    $yaml = ConvertTo-EnvironmentYaml -Current $config -Values $ids
    Set-Content -Path "$root/config/environments/$Environment.yaml" -Value $yaml -NoNewline
    $teamsAppId = $app.teamsAppId
    Write-Output "Registered bot $($app.botId) with Teams app $teamsAppId; both are in config/environments/$Environment.yaml."
    Write-Output "Install link: $($app.installLink)"
}

# Only 1:1 chats: the CLI also puts team and groupChat in the manifest (design §4.1).
if ($teamsAppId -and $PSCmdlet.ShouldProcess($teamsAppId, 'Set bot scope to personal')) {
    $null = Invoke-TeamsCli -Arguments @('app', 'update', $teamsAppId, '--scopes', 'personal')
    Write-Output "Teams app ${teamsAppId}: bot scope is personal."
}
