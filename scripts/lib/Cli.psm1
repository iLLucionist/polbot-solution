# Calling the external CLIs, az, git, teams and uv (design §12.4, "De basis").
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
    .DESCRIPTION
    A failed command is tried again when Attempts asks for it: a role that was just
    granted can take minutes to work (design §12.4). Every failure counts, also one
    that a second try cannot fix; az prints its own error each time.
    .PARAMETER Arguments
    The az arguments, without "az" and without an output format.
    .PARAMETER Attempts
    How often to try; more than one only for a call that needs a new role.
    .PARAMETER DelaySeconds
    How long to wait between two attempts.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [string[]] $Arguments,
        [ValidateRange(1, 10)] [int] $Attempts = 1,
        [ValidateRange(0, 600)] [int] $DelaySeconds = 30
    )

    foreach ($attempt in 1..$Attempts) {
        # Run az; its exit code says whether it worked. Empty output comes back as it
        # is: some commands, such as group delete, print nothing.
        $output = & az @Arguments --output json --only-show-errors
        if ($LASTEXITCODE -eq 0) { return $output ? ($output | ConvertFrom-Json) : $output }

        # Wait before the next attempt.
        if ($attempt -lt $Attempts) { Start-Sleep -Seconds $DelaySeconds }
    }

    throw "az $(Get-CommandName -Arguments $Arguments) failed with exit code $LASTEXITCODE after $Attempts attempt(s)."
}

function Invoke-Git {
    <#
    .SYNOPSIS
    Runs one git command in a working tree and returns its output lines. The only function that calls git.
    .PARAMETER Path
    The working tree, such as the root of this repository.
    .PARAMETER Arguments
    The git arguments, without "git".
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Path,
        [Parameter(Mandatory)] [string[]] $Arguments
    )

    # Run git in that tree; its exit code says whether it worked.
    $output = & git -C $Path @Arguments
    if ($LASTEXITCODE -eq 0) { return $output }

    throw "git $(Get-CommandName -Arguments $Arguments) failed with exit code $LASTEXITCODE."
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

function Invoke-Uv {
    <#
    .SYNOPSIS
    Runs one command of a uv project from its folder and lets its output through. The only function that calls uv.
    .DESCRIPTION
    uv run starts in the project folder, so relative paths and the defaults of the
    command resolve from there. The command prints its own errors.
    .PARAMETER Path
    The project folder, such as the root of this repository.
    .PARAMETER Arguments
    The arguments after "uv run": the command and its options.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [string] $Path,
        [Parameter(Mandatory)] [string[]] $Arguments
    )

    # Run it from that folder; its exit code says whether it worked.
    & uv --directory $Path run @Arguments
    if ($LASTEXITCODE -ne 0) { throw "uv run $(Get-CommandName -Arguments $Arguments) failed with exit code $LASTEXITCODE." }
}
