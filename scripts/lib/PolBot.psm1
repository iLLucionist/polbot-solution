#Requires -Modules powershell-yaml

# Base for the deploy scripts (design §12.4). First version from C00: read the
# environment configuration and call az. C01 adds retry, outputs and validation (N-06).

function Get-AzCommandName {
    <#
    .SYNOPSIS
    Returns the az command without its options, for error messages: an option value can be a secret.
    .PARAMETER Arguments
    The az arguments, without "az".
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string[]] $Arguments
    )

    return $Arguments.Where({ $_.StartsWith('-') }, 'Until') -join ' '
}

function Invoke-Az {
    <#
    .SYNOPSIS
    Runs one az command and returns its JSON output as objects. The only function that calls az.
    .PARAMETER Arguments
    The az arguments, without "az" and without an output format.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [string[]] $Arguments
    )

    # Run az; its exit code says whether it worked.
    $json = & az @Arguments --output json --only-show-errors
    if ($LASTEXITCODE -eq 0) { return $json | ConvertFrom-Json }

    throw "az $(Get-AzCommandName -Arguments $Arguments) failed with exit code $LASTEXITCODE."
}

function Get-EnvironmentConfig {
    <#
    .SYNOPSIS
    Returns the content of config/environments/<env>.yaml.
    .PARAMETER Environment
    The environment key, for example sandbox.
    #>
    [CmdletBinding()]
    [OutputType([hashtable])]
    param(
        [Parameter(Mandatory)] [string] $Environment
    )

    # The file exists once init-environment.ps1 has run for this environment.
    $path = Join-Path $PSScriptRoot "../../config/environments/$Environment.yaml"
    if (-not (Test-Path $path)) {
        throw "config/environments/$Environment.yaml not found; run scripts/init-environment.ps1 first."
    }

    return Get-Content $path -Raw | ConvertFrom-Yaml
}
