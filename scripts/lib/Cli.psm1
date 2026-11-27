# Calling the external CLIs, az and teams (design §12.4, "De basis").
# Generic: knows nothing of PolBot. One function calls each CLI; an error names the
# command without its options, because an option value can be a secret.
# Uses no other module.

function Get-CommandName {
    <#
    .SYNOPSIS
    Returns a CLI command without its options, for error messages: an option value can be a secret.
    .PARAMETER Arguments
    The arguments of the command, without the name of the CLI.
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
    $output = & az @Arguments --output json --only-show-errors

    # Empty output comes back as it is; some commands, such as group delete, print nothing.
    if ($LASTEXITCODE -eq 0) { return $output ? ($output | ConvertFrom-Json) : $output }

    throw "az $(Get-CommandName -Arguments $Arguments) failed with exit code $LASTEXITCODE."
}

function Invoke-TeamsCli {
    <#
    .SYNOPSIS
    Runs one command of the Teams CLI and returns its JSON output as objects. The only function that calls teams.
    .DESCRIPTION
    With --json the CLI asks no questions and reports an error as JSON; the error of
    this function repeats that report. The builder runs teams login beforehand.
    .PARAMETER Arguments
    The teams arguments, without "teams" and without --json.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [string[]] $Arguments
    )

    # Run the CLI; its exit code says whether it worked.
    $output = & teams @Arguments --json
    if ($LASTEXITCODE -eq 0) { return $output | ConvertFrom-Json }

    throw "teams $(Get-CommandName -Arguments $Arguments) failed with exit code ${LASTEXITCODE}: $($output -join ' ')"
}
