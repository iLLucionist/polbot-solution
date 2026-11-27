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
    .PARAMETER Text
    Return the output lines as az prints them, for commands that print text for a
    reader, such as what-if.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [string[]] $Arguments,
        [switch] $Text
    )

    # Run az; its exit code says whether it worked.
    $format = $Text ? @() : @('--output', 'json')
    $output = & az @Arguments @format --only-show-errors
    # Text and empty output come back as they are; some commands, such as group delete, print nothing.
    if ($LASTEXITCODE -eq 0) { return ($Text -or -not $output) ? $output : ($output | ConvertFrom-Json) }

    throw "az $(Get-AzCommandName -Arguments $Arguments) failed with exit code $LASTEXITCODE."
}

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

function Initialize-ResourceGroup {
    <#
    .SYNOPSIS
    Creates the resource group of an environment when it is missing; returns true when it created one.
    .PARAMETER Config
    The environment configuration: resourceGroup, primaryRegion and subscriptionId.
    #>
    [CmdletBinding()]
    [OutputType([bool])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config
    )

    # Leave an existing group alone, so a second run changes nothing.
    $group = '--name', $Config['resourceGroup'], '--subscription', $Config['subscriptionId']
    if (Invoke-Az -Arguments (@('group', 'exists') + $group)) { return $false }

    # Create it in the primary region.
    $null = Invoke-Az -Arguments (@('group', 'create') + $group + @('--location', $Config['primaryRegion']))
    return $true
}
