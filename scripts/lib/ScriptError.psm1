# The one error format of the scripts: the script name and the message on one
# line, after which the script exits with 1 (design §12.4, "De basis").
# Generic. Uses no other module.

function Format-ScriptError {
    <#
    .SYNOPSIS
    Returns the one error line of a failed script: its file name and the message of the error.
    .PARAMETER Script
    The path of the script, as $PSCommandPath gives it.
    .PARAMETER ErrorRecord
    The error that stopped the script.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Script,
        [Parameter(Mandatory)] [System.Management.Automation.ErrorRecord] $ErrorRecord
    )

    return '{0}: {1}' -f (Split-Path -Leaf $Script), $ErrorRecord.Exception.Message
}

function Write-ScriptError {
    <#
    .SYNOPSIS
    Writes the one error line of a failed script to the error output.
    .DESCRIPTION
    Each script calls it from its trap and then exits with 1, so a caller and a
    pipeline see the same line and the same exit code from every script.
    .PARAMETER Script
    The path of the script, as $PSCommandPath gives it.
    .PARAMETER ErrorRecord
    The error that stopped the script.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [string] $Script,
        [Parameter(Mandatory)] [System.Management.Automation.ErrorRecord] $ErrorRecord
    )

    $Host.UI.WriteErrorLine((Format-ScriptError -Script $Script -ErrorRecord $ErrorRecord))
}
