# The arguments of the Teams CLI calls that set what Teams shows of the app, from
# config/teams-app.yaml (design §4.1, §12.4). Specific.
# Uses no other module.

function Get-TeamsAppUpdateArgumentList {
    <#
    .SYNOPSIS
    Returns the arguments of the one teams app update call: scope personal and the app details from config/teams-app.yaml.
    .DESCRIPTION
    Every option goes as --option=value in one argument. The Teams CLI (3.1.0) has
    --version as an option of its own program: a separate "--version 1.1.0" prints
    the CLI version and updates nothing. The same form keeps a value that starts with
    "-" from being read as an option. With --version the CLI does not raise the
    version itself (design §12.4).
    .PARAMETER TeamsAppId
    The Teams app ID from the environment file.
    .PARAMETER AppConfig
    The content of config/teams-app.yaml.
    .PARAMETER ColorIconPath
    Path of the 192 by 192 PNG; left out when empty.
    .PARAMETER OutlineIconPath
    Path of the 32 by 32 PNG; left out when empty.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $TeamsAppId,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $AppConfig,
        [string] $ColorIconPath,
        [string] $OutlineIconPath
    )

    # Teams refuses a short description of more than 80 characters.
    $short = [string] $AppConfig['shortDescription']
    if ($short.Length -gt 80) {
        throw "shortDescription in config/teams-app.yaml has $($short.Length) characters; at most 80."
    }

    # Scope and details always; each icon only when there is a file for it.
    $arguments = @(
        'app', 'update', $TeamsAppId, '--scopes=personal',
        "--developer=$($AppConfig['developer'])",
        "--short-description=$short",
        "--long-description=$($AppConfig['longDescription'])",
        "--version=$($AppConfig['version'])"
    )
    if ($ColorIconPath) { $arguments += "--color-icon=$ColorIconPath" }
    if ($OutlineIconPath) { $arguments += "--outline-icon=$OutlineIconPath" }
    return $arguments
}

function Get-AccentColorArgumentList {
    <#
    .SYNOPSIS
    Returns the arguments of the teams app manifest update call that sets the accent colour.
    .DESCRIPTION
    teams app update has no option for the accent colour (design §12.4). The CLI
    parses the value after "accentColor=" as JSON, so the colour goes with its
    double quotes. --yes is a global option that --json requires here.
    .PARAMETER TeamsAppId
    The Teams app ID from the environment file.
    .PARAMETER AccentColor
    A colour code: "#" and six hexadecimal digits, such as #4464EE.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $TeamsAppId,
        [Parameter(Mandatory)] [AllowEmptyString()] [string] $AccentColor
    )

    if ($AccentColor -notmatch '^#[0-9A-Fa-f]{6}$') {
        throw "accentColor in config/teams-app.yaml is '$AccentColor'; expected # and six hexadecimal digits, such as #4464EE."
    }
    return [string[]] @('app', 'manifest', 'update', $TeamsAppId, "--set-json=accentColor=""$AccentColor""", '--yes')
}
