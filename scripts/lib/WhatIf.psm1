# Summary of an az what-if: changes, lines what-if cannot evaluate, and known
# noise, with one verdict that promises no more than what-if knows (design §12.4).
# Generic: the known noise comes in as a parameter.
# Uses Invoke-Az (Cli.psm1).

function Get-ResourceType {
    <#
    .SYNOPSIS
    Returns the resource type of a resource name, such as Microsoft.Storage/storageAccounts/blobServices.
    .PARAMETER Name
    The resource ID from its provider on, such as Microsoft.Storage/storageAccounts/st1/blobServices/default.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Name
    )

    # Namespace, then every other segment: the type names between the resource names.
    $parts = $Name -split '/'
    $types = for ($i = 1; $i -lt $parts.Count; $i += 2) { $parts[$i] }
    return (@($parts[0]) + $types) -join '/'
}

function Get-DeltaKind {
    <#
    .SYNOPSIS
    Returns how to read one property change of a what-if: change, unknown or noise, with the reason.
    .PARAMETER Delta
    One entry of the delta of a change, as az deployment group what-if returns it.
    .PARAMETER KnownPaths
    Property paths of this resource type that Azure fills in and the templates do not set.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [object] $Delta,
        [string[]] $KnownPaths
    )

    # A property Azure fills in that the template does not set, on the reviewed list.
    if ($Delta.propertyChangeType -eq 'Delete' -and $Delta.path -in $KnownPaths) {
        return [pscustomobject]@{ Kind = 'noise'; Reason = 'filled in by Azure, not set by the template' }
    }
    if ($Delta.propertyChangeType -eq 'NoEffect') { return [pscustomobject]@{ Kind = 'noise'; Reason = 'no effect' } }

    # A value what-if cannot work out beforehand, such as a reference(): the deployment decides.
    if ($Delta.after -is [string] -and $Delta.after.StartsWith('[')) {
        return [pscustomobject]@{ Kind = 'unknown'; Reason = 'what-if cannot evaluate this value before the deployment' }
    }

    # Anything else is a change, also a deleted property that is not on the list.
    $values = '{0} -> {1}' -f (ConvertTo-Json $Delta.before -Compress -Depth 10), (ConvertTo-Json $Delta.after -Compress -Depth 10)
    return [pscustomobject]@{ Kind = 'change'; Reason = $values }
}

function Expand-WhatIfDelta {
    <#
    .SYNOPSIS
    Returns the property changes inside one what-if delta, each with its full path.
    .DESCRIPTION
    what-if nests the changes of an array under children, with paths relative to
    their parent. A delta without children is one change and is returned as it is.
    .PARAMETER Delta
    One entry of the delta of a change, as az deployment group what-if returns it.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [object] $Delta
    )

    # A change of its own: nothing to unpack.
    if (-not $Delta.children) { return $Delta }

    # The changes inside, with the parent's path in front: an index for an array item, a name otherwise.
    foreach ($child in $Delta.children) {
        $path = if ($Delta.propertyChangeType -eq 'Array') { "$($Delta.path)[$($child.path)]" } else { "$($Delta.path).$($child.path)" }
        $inner = [pscustomobject]@{
            path = $path; propertyChangeType = $child.propertyChangeType
            before = $child.before; after = $child.after; children = $child.children
        }
        Expand-WhatIfDelta -Delta $inner
    }
}

function ConvertTo-WhatIfLine {
    <#
    .SYNOPSIS
    Returns the lines of one what-if change, each marked as change, unknown or noise.
    .DESCRIPTION
    An unchanged resource gives no line. Anything this function does not recognise
    is a change, so nothing new is hidden.
    .PARAMETER Change
    One entry of the changes of az deployment group what-if.
    .PARAMETER KnownNoise
    Property paths Azure fills in, by resource type (config/whatif-noise.yaml).
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [object] $Change,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $KnownNoise
    )

    # Nothing changes, or what-if leaves the resource out on purpose.
    if ($Change.changeType -in 'NoChange', 'Ignore') { return }
    $name = $Change.resourceId -replace '^.*/resourceGroups/[^/]+/providers/', ''

    # A role assignment named after a principal ID that exists only during the deployment (design §12.2).
    if ($Change.changeType -eq 'Unsupported' -and $Change.resourceId -match "([^/']+)', 'Microsoft.Authorization/roleAssignments'") {
        return [pscustomobject]@{ Kind = 'unknown'; Line = "Role assignment on $($Matches[1]): what-if cannot evaluate its name before the deployment" }
    }

    # A changed resource: each property change gets its own kind, also one inside an array.
    if ($Change.changeType -eq 'Modify') {
        $knownPaths = @($KnownNoise[(Get-ResourceType -Name $name)])
        $deltas = foreach ($delta in $Change.delta) { Expand-WhatIfDelta -Delta $delta }
        $lines = foreach ($delta in $deltas) {
            $kind = Get-DeltaKind -Delta $delta -KnownPaths $knownPaths
            [pscustomobject]@{ Kind = $kind.Kind; Line = "Modify $name $($delta.path): $($kind.Reason)" }
        }
        return $lines
    }

    # Anything else is a change: Create, Delete, Deploy, or an Unsupported this function does not know.
    return [pscustomobject]@{ Kind = 'change'; Line = "$($Change.changeType) $name" }
}

function Get-WhatIfSummary {
    <#
    .SYNOPSIS
    Splits the changes of a what-if into changes, lines it cannot evaluate, and known noise.
    .PARAMETER Changes
    The changes of az deployment group what-if --no-pretty-print.
    .PARAMETER KnownNoise
    Property paths Azure fills in, by resource type (config/whatif-noise.yaml).
    .OUTPUTS
    An object with Changes, Unknown and Ignored, each a list of lines. No Changes
    means what-if sees nothing change; the Unknown lines are decided by the deployment.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [AllowEmptyCollection()] [object[]] $Changes,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $KnownNoise
    )

    # Select-Object, not ForEach-Object: under a script's -WhatIf, ForEach-Object skips reading the property.
    $lines = foreach ($change in $Changes) { ConvertTo-WhatIfLine -Change $change -KnownNoise $KnownNoise }
    return [pscustomobject]@{
        Changes = @($lines | Where-Object Kind -EQ 'change' | Select-Object -ExpandProperty Line)
        Unknown = @($lines | Where-Object Kind -EQ 'unknown' | Select-Object -ExpandProperty Line)
        Ignored = @($lines | Where-Object Kind -EQ 'noise' | Select-Object -ExpandProperty Line)
    }
}

function Format-WhatIfVerdict {
    <#
    .SYNOPSIS
    Returns the one-line verdict of a what-if summary, naming each group that has lines.
    .DESCRIPTION
    With lines what-if cannot evaluate, "no changes" becomes "no changes that what-if
    can see": the deployment decides those lines, so the verdict promises no more.
    .PARAMETER Template
    The Bicep file the what-if is for, such as foundation.bicep.
    .PARAMETER Summary
    The result of Get-WhatIfSummary.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Template,
        [Parameter(Mandatory)] [pscustomobject] $Summary
    )

    # What changes for sure, or how far what-if can vouch for no change.
    $verdict = if ($Summary.Changes.Count) { "$($Summary.Changes.Count) change(s)" }
    elseif ($Summary.Unknown.Count) { 'no changes that what-if can see' }
    else { 'no changes' }

    # Then the lines the deployment decides and the known noise, when there are any.
    $parts = @("${Template}: $verdict")
    if ($Summary.Unknown.Count) { $parts += "$($Summary.Unknown.Count) line(s) what-if cannot evaluate, decided by the deployment" }
    if ($Summary.Ignored.Count) { $parts += "$($Summary.Ignored.Count) known noise line(s) ignored (config/whatif-noise.yaml)" }
    return ($parts -join '; ') + '.'
}

function Format-WhatIfReport {
    <#
    .SYNOPSIS
    Returns the lines a script prints for a what-if: each line with its group, then the verdict.
    .PARAMETER Template
    The Bicep file the what-if is for, such as foundation.bicep.
    .PARAMETER Summary
    The result of Get-WhatIfSummary.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Template,
        [Parameter(Mandatory)] [pscustomobject] $Summary
    )

    # The changes first, then what the deployment decides, then the known noise, then one verdict.
    foreach ($line in $Summary.Changes) { "  change   $line" }
    foreach ($line in $Summary.Unknown) { "  unknown  $line" }
    foreach ($line in $Summary.Ignored) { "  ignored  $line" }
    Format-WhatIfVerdict -Template $Template -Summary $Summary
}

function Invoke-WhatIf {
    <#
    .SYNOPSIS
    Runs the what-if of one deployment and returns the lines to print, ending with the verdict.
    .PARAMETER Arguments
    The arguments after az deployment group what-if: the target and the template.
    .PARAMETER Template
    The Bicep file the what-if is for, such as foundation.bicep.
    .PARAMETER KnownNoise
    Property paths Azure fills in, by resource type (config/whatif-noise.yaml).
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string[]] $Arguments,
        [Parameter(Mandatory)] [string] $Template,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $KnownNoise
    )

    # Ask for the changes as data, split them into groups and word them (design §12.4).
    $whatIf = Invoke-Az -Arguments (@('deployment', 'group', 'what-if', '--no-pretty-print') + $Arguments)
    $summary = Get-WhatIfSummary -Changes $whatIf.changes -KnownNoise $KnownNoise
    return Format-WhatIfReport -Template $Template -Summary $summary
}
