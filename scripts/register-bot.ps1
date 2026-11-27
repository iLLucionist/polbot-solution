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
prints no secret. Every run then sets the accent colour and, in one teams app
update call, the bot scope personal, the developer, both descriptions and the
version from config/teams-app.yaml, with the icons in assets/teams-app/ when they
are there. A second run registers nothing and changes nothing.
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
# Load the base with -WhatIf off: powershell-yaml creates aliases as it loads, which
# -WhatIf would only announce. No #Requires -Modules: with it, pwsh -File (7.7) ends
# with exit code 0 even after exit 1.
$whatIf = $WhatIfPreference
$WhatIfPreference = $false
Import-Module "$PSScriptRoot/lib/PolBot.psd1" -Force
$WhatIfPreference = $whatIf
trap { Write-ScriptError -Script $PSCommandPath -ErrorRecord $_; exit 1 }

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

# What Teams shows of the app, and the icons that are there; a missing icon keeps the current one.
$appConfig = Get-Content "$root/config/teams-app.yaml" -Raw | ConvertFrom-Yaml
$colorIcon = Join-Path $root 'assets/teams-app/color.png'
$outlineIcon = Join-Path $root 'assets/teams-app/outline.png'
$iconPaths = @{
    ColorIconPath   = (Test-Path $colorIcon) ? $colorIcon : ''
    OutlineIconPath = (Test-Path $outlineIcon) ? $outlineIcon : ''
}
if (-not $teamsAppId) { return }

# Build both calls before making either: a wrong value in the config then changes nothing.
$accentArguments = Get-AccentColorArgumentList -TeamsAppId $teamsAppId -AccentColor $appConfig['accentColor']
$updateArguments = Get-TeamsAppUpdateArgumentList -TeamsAppId $teamsAppId -AppConfig $appConfig @iconPaths

# The accent colour first: a changed colour raises the version, which the call after it sets back.
if ($PSCmdlet.ShouldProcess($teamsAppId, "Set accent colour $($appConfig['accentColor'])")) {
    $null = Invoke-TeamsCli -Arguments $accentArguments
    Write-Output "Teams app ${teamsAppId}: accent colour is $($appConfig['accentColor'])."
}

# Only 1:1 chats, as the CLI also puts team and groupChat in the manifest (design §4.1), and the app details.
if ($PSCmdlet.ShouldProcess($teamsAppId, 'Set bot scope to personal and the app details')) {
    $null = Invoke-TeamsCli -Arguments $updateArguments
    $icons = @($iconPaths.Values.Where({ $_ }) | Split-Path -Leaf) -join ', '
    Write-Output "Teams app ${teamsAppId}: bot scope is personal; version $($appConfig['version']); icons: $($icons ? $icons : 'none, the current ones stay')."
}
