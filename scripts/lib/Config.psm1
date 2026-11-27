# Reading the configuration of PolBot: config/environments/<env>.yaml
# (design §12.1). Specific.
# Uses no other module.

function Get-EnvironmentConfig {
    <#
    .SYNOPSIS
    Returns the content of config/environments/<env>.yaml, keys in the order of the file.
    .PARAMETER Environment
    The environment key, for example sandbox.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [string] $Environment
    )

    # The file exists once init-environment.ps1 has run for this environment.
    $path = Join-Path $PSScriptRoot "../../config/environments/$Environment.yaml"
    if (-not (Test-Path $path)) {
        throw "config/environments/$Environment.yaml not found; run scripts/init-environment.ps1 first."
    }

    return Get-Content $path -Raw | ConvertFrom-Yaml -Ordered
}
