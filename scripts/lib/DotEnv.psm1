# Reading one key from the lines of a .env file without showing its value
# (design §4.1). Generic.
# Uses no other module.

function Get-EnvFileValue {
    <#
    .SYNOPSIS
    Returns the value of one key from the lines of a .env file, without quotes around it.
    .DESCRIPTION
    The key must be there exactly once and have a value. An error names the key
    and never a value: the value can be a secret.
    .PARAMETER Lines
    The lines of the file, each as KEY=value.
    .PARAMETER Name
    The key, such as CLIENT_SECRET.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [AllowEmptyString()] [string[]] $Lines,
        [Parameter(Mandatory)] [string] $Name
    )

    # The lines that set this key: exactly one, or the file is not what the Teams CLI wrote.
    $prefix = "$Name="
    $found = @($Lines | Where-Object { $_.StartsWith($prefix) })
    if ($found.Count -ne 1) { throw "Expected one line $prefix in the file, found $($found.Count)." }

    # The value, without spaces or quotes around it.
    $value = $found[0].Substring($prefix.Length).Trim().Trim('"', "'")
    if (-not $value) { throw "$Name is empty in the file." }
    return $value
}
