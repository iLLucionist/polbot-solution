# The state of a working tree: its commit and whether it has changes that are not
# committed, for the image tag (design §12.4). Generic.
# Uses Invoke-Git (Cli.psm1).

function Get-GitCommit {
    <#
    .SYNOPSIS
    Returns the commit a working tree is on and whether it has changes that are not committed.
    .DESCRIPTION
    Files that git does not track yet count as changes: az acr build sends them
    along with the build context.
    .PARAMETER Path
    The working tree, such as the root of this repository.
    .OUTPUTS
    An object with Hash, the full commit hash, and IsDirty.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [string] $Path
    )

    $hash = Invoke-Git -Path $Path -Arguments 'rev-parse', 'HEAD'
    $changes = Invoke-Git -Path $Path -Arguments 'status', '--porcelain'
    return [pscustomobject]@{ Hash = [string] $hash; IsDirty = [bool] $changes }
}
