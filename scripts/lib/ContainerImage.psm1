# The tag of a container image and whether a registry holds it (design §12.4,
# "De image-tag"). Generic: knows nothing of PolBot's registry or repository.
# Uses Invoke-Az (Cli.psm1).

function Get-ImageTag {
    <#
    .SYNOPSIS
    Returns the image tag of a commit: the short hash, plus a timestamp when the working tree has changes.
    .DESCRIPTION
    The same clean commit always gives the same tag, so a second run finds the image
    and builds nothing. A tree with changes gets the time in UTC added, as
    yyyyMMddHHmmss, so it never reuses an image (design §12.4).
    .PARAMETER CommitHash
    The full hash of the commit.
    .PARAMETER IsDirty
    Whether the working tree has changes that are not committed.
    .PARAMETER Now
    The clock, passed in so the function stays pure.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $CommitHash,
        [Parameter(Mandatory)] [bool] $IsDirty,
        [Parameter(Mandatory)] [datetime] $Now
    )

    # A clean tree is named by its commit alone.
    $short = $CommitHash.Substring(0, 7)
    if (-not $IsDirty) { return $short }

    # A tree with changes gets a timestamp.
    return '{0}-{1:yyyyMMddHHmmss}' -f $short, $Now.ToUniversalTime()
}

function Test-ImageTag {
    <#
    .SYNOPSIS
    Returns whether a container registry holds an image under a tag.
    .PARAMETER Registry
    The name of the registry.
    .PARAMETER Subscription
    The subscription of the registry.
    .PARAMETER Repository
    The repository in the registry, such as orchestrator.
    .PARAMETER Tag
    The tag to look for.
    #>
    [CmdletBinding()]
    [OutputType([bool])]
    param(
        [Parameter(Mandatory)] [string] $Registry,
        [Parameter(Mandatory)] [string] $Subscription,
        [Parameter(Mandatory)] [string] $Repository,
        [Parameter(Mandatory)] [string] $Tag
    )

    # Look for the repository first: show-tags fails on one that does not exist yet, as before the first build.
    $registryArguments = '--name', $Registry, '--subscription', $Subscription
    $repositories = Invoke-Az -Arguments (@('acr', 'repository', 'list') + $registryArguments)
    if ($Repository -notin $repositories) { return $false }

    # Then the tag in that repository.
    $found = Invoke-Az -Arguments (@('acr', 'repository', 'show-tags') + $registryArguments + @('--repository', $Repository, '--query', "[?@=='$Tag']"))
    return [bool] $found
}
