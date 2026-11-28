# The readiness check of a Container App after a rollout: wait until its newest
# revision is the ready one that gets the traffic, then ask the readiness path at the
# address of that revision (design §14.1). Generic: knows Container Apps and HTTP,
# nothing of PolBot.
# Uses Invoke-Az (Cli.psm1).

function Get-DeployedResourceId {
    <#
    .SYNOPSIS
    Returns the ID of the one resource of a type among the resources a deployment reports.
    .DESCRIPTION
    Matches a top-level type only, such as Microsoft.App/containerApps.
    .PARAMETER OutputResources
    The outputResources of a deployment: objects with an id.
    .PARAMETER ResourceType
    The resource type, such as Microsoft.App/containerApps.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [object[]] $OutputResources,
        [Parameter(Mandatory)] [string] $ResourceType
    )

    $pattern = "/providers/$([regex]::Escape($ResourceType))/[^/]+$"
    $ids = @($OutputResources.ForEach({ $_.id }).Where({ $_ -match $pattern }))
    if ($ids.Count -ne 1) { throw "The deployment reports $($ids.Count) resources of type $ResourceType; expected one." }
    return $ids[0]
}

function Test-LatestRevisionServing {
    <#
    .SYNOPSIS
    Returns whether the newest revision of a Container App is also the ready revision and gets traffic.
    .DESCRIPTION
    Until a new revision is ready, the old one keeps answering the address of the
    app. A traffic weight belongs to the newest revision when it names it, or when
    it points at the latest ready revision.
    .PARAMETER State
    The revision state of the app: latest, ready (revision names) and traffic (its traffic weights).
    #>
    [CmdletBinding()]
    [OutputType([bool])]
    param(
        [Parameter(Mandatory)] [pscustomobject] $State
    )

    # The newest revision must be the ready one.
    if (-not $State.latest -or $State.latest -ne $State.ready -or -not $State.traffic) { return $false }

    # And some traffic must go to it.
    foreach ($weight in $State.traffic) {
        $toLatest = $weight.PSObject.Properties['latestRevision']?.Value -eq $true
        $named = $weight.PSObject.Properties['revisionName']?.Value -eq $State.latest
        if (($toLatest -or $named) -and $weight.PSObject.Properties['weight']?.Value -gt 0) { return $true }
    }
    return $false
}

function Wait-LatestRevision {
    <#
    .SYNOPSIS
    Waits until the newest revision of a Container App is the ready revision that gets traffic; returns its name.
    .PARAMETER AppId
    Resource ID of the Container App.
    .PARAMETER Attempts
    How often to look.
    .PARAMETER DelaySeconds
    How long to wait between two looks.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $AppId,
        [Parameter(Mandatory)] [ValidateRange(1, 100)] [int] $Attempts,
        [Parameter(Mandatory)] [ValidateRange(0, 600)] [int] $DelaySeconds
    )

    # Ask only the revision names and the traffic: the app also holds its environment variables.
    $query = '{latest: properties.latestRevisionName, ready: properties.latestReadyRevisionName, traffic: properties.configuration.ingress.traffic}'
    foreach ($attempt in 1..$Attempts) {
        $state = Invoke-Az -Arguments @('containerapp', 'show', '--ids', $AppId, '--query', $query)
        if (Test-LatestRevisionServing -State $state) { return $state.latest }

        # Wait before the next look.
        if ($attempt -lt $Attempts) { Start-Sleep -Seconds $DelaySeconds }
    }

    throw "Revision $($state.latest) is not the ready revision with traffic after $Attempts attempt(s); the ready revision is $($state.ready). Its system logs say why."
}

function Get-RevisionFqdn {
    <#
    .SYNOPSIS
    Returns the host name of one revision of a Container App: only that revision answers it.
    .PARAMETER AppId
    Resource ID of the Container App.
    .PARAMETER Revision
    Name of the revision.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $AppId,
        [Parameter(Mandatory)] [string] $Revision
    )

    return Invoke-Az -Arguments @('containerapp', 'revision', 'show', '--ids', $AppId, '--revision', $Revision, '--query', 'properties.fqdn')
}

function Get-HttpStatusCode {
    <#
    .SYNOPSIS
    Sends one GET to an address and returns the HTTP status code. The only function that sends an HTTP request.
    .DESCRIPTION
    A status that is not 2xx comes back as a code; an address that cannot be
    reached stops with the error of Invoke-WebRequest. Shows no progress bar.
    .PARAMETER Uri
    The address, such as https://<host>/health/ready.
    #>
    [CmdletBinding()]
    [OutputType([int])]
    param(
        [Parameter(Mandatory)] [string] $Uri
    )

    # No progress bar: a terminal draws it as blank lines between the output of the script.
    return (Invoke-WebRequest -Uri $Uri -Method Get -SkipHttpErrorCheck -TimeoutSec 30 -ProgressAction SilentlyContinue).StatusCode
}

function Invoke-ContainerAppReadinessCheck {
    <#
    .SYNOPSIS
    Waits for the newest revision of a Container App to get the traffic, then fails unless that revision answers 200 on a path; returns the revision and the address asked.
    .DESCRIPTION
    The path is asked at the address of the revision itself, so the answer cannot
    come from the old revision while the traffic moves over.
    .PARAMETER AppId
    Resource ID of the Container App.
    .PARAMETER ReadinessPath
    The readiness path of the app, such as /health/ready.
    .PARAMETER Attempts
    How often to look at the revisions.
    .PARAMETER DelaySeconds
    How long to wait between two looks.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [string] $AppId,
        [Parameter(Mandatory)] [string] $ReadinessPath,
        [Parameter(Mandatory)] [int] $Attempts,
        [Parameter(Mandatory)] [int] $DelaySeconds
    )

    # First the new revision, or the old one still answers the address of the app; then
    # the readiness path at the address of the new revision.
    $revision = Wait-LatestRevision -AppId $AppId -Attempts $Attempts -DelaySeconds $DelaySeconds
    $uri = "https://$(Get-RevisionFqdn -AppId $AppId -Revision $revision)$ReadinessPath"
    $status = Get-HttpStatusCode -Uri $uri
    if ($status -ne 200) { throw "$uri answered $status on revision $revision; expected 200." }
    return [pscustomobject]@{ Revision = $revision; Uri = $uri }
}
