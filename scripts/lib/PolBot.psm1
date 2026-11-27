#Requires -Modules powershell-yaml

# Base for the deploy scripts (design §12.4). First version from C00: read the
# environment configuration, call az and the Teams CLI, build the arguments of the Teams
# app details, read a deployment output, read a key from a .env file, copy a secret
# from vault to vault and summarise a what-if. C01 adds retry, writing outputs and validation (N-06).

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

function Get-DeploymentOutput {
    <#
    .SYNOPSIS
    Returns one output of an earlier deployment in the resource group of an environment.
    .PARAMETER Config
    The environment configuration: resourceGroup and subscriptionId.
    .PARAMETER Deployment
    The name of the deployment, such as foundation.
    .PARAMETER Name
    The name of the output, such as registryName.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config,
        [Parameter(Mandatory)] [string] $Deployment,
        [Parameter(Mandatory)] [string] $Name
    )

    # Read the outputs of the deployment as Azure keeps them.
    $outputs = Invoke-Az -Arguments @(
        'deployment', 'group', 'show', '--name', $Deployment,
        '--resource-group', $Config['resourceGroup'], '--subscription', $Config['subscriptionId'],
        '--query', 'properties.outputs'
    )

    # A missing output means the deployment ran from an older template.
    if (-not $outputs -or -not $outputs.PSObject.Properties[$Name]) {
        throw "Deployment $Deployment has no output $Name; deploy it again first."
    }
    return $outputs.$Name.value
}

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

function Copy-VaultSecret {
    <#
    .SYNOPSIS
    Copies one secret from a Key Vault to another under the same name and returns the ID of the secret in the target.
    .DESCRIPTION
    For a vault that is replaced while the old one still exists (design §12.4, "Een
    vault vervangen"). The value stays inside this function: it is not returned,
    printed or written to a file. When the target already holds the same value
    nothing is stored, so a second run makes no new version. The caller needs Key
    Vault Secrets Officer on both vaults.
    .PARAMETER Subscription
    The subscription of both vaults.
    .PARAMETER SourceVault
    The name of the vault that holds the secret.
    .PARAMETER TargetVault
    The name of the vault that receives it.
    .PARAMETER Name
    The name of the secret, the same in both vaults.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Subscription,
        [Parameter(Mandatory)] [string] $SourceVault,
        [Parameter(Mandatory)] [string] $TargetVault,
        [Parameter(Mandatory)] [string] $Name
    )

    # Read the value from the source.
    $byName = '--subscription', $Subscription, '--name', $Name
    $value = Invoke-Az -Arguments (@('keyvault', 'secret', 'show', '--vault-name', $SourceVault) + $byName + @('--query', 'value'))

    # Leave the target alone when it already holds this value. List first: show fails on a secret that is not there.
    $target = '--vault-name', $TargetVault, '--subscription', $Subscription
    $found = Invoke-Az -Arguments (@('keyvault', 'secret', 'list') + $target + @('--query', "[?name=='$Name'].id"))
    if ($found) {
        $current = Invoke-Az -Arguments (@('keyvault', 'secret', 'show', '--vault-name', $TargetVault) + $byName + @('--query', '{id:id, value:value}'))
        if ($current.value -ceq $value) { return $current.id }
    }

    # Store it. --value=... as one argument: az reads a value that starts with a dash as an option otherwise.
    return Invoke-Az -Arguments (@('keyvault', 'secret', 'set') + $target + @('--name', $Name, "--value=$value", '--query', 'id'))
}

function Get-TeamsAppUpdateArgumentList {
    <#
    .SYNOPSIS
    Returns the arguments of the one teams app update call: scope personal and the app details from config/teams-app.yaml.
    .DESCRIPTION
    Every option goes as --option=value in one argument. The Teams CLI (3.1.0) has
    --version as an option of its own program: a separate "--version 1.1.0" prints
    the CLI version and updates nothing. The same form keeps a value that starts with
    "-" from being read as an option. With --version the CLI does not raise the
    version itself (design §12.4).
    .PARAMETER TeamsAppId
    The Teams app ID from the environment file.
    .PARAMETER AppConfig
    The content of config/teams-app.yaml.
    .PARAMETER ColorIconPath
    Path of the 192 by 192 PNG; left out when empty.
    .PARAMETER OutlineIconPath
    Path of the 32 by 32 PNG; left out when empty.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $TeamsAppId,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $AppConfig,
        [string] $ColorIconPath,
        [string] $OutlineIconPath
    )

    # Teams refuses a short description of more than 80 characters.
    $short = [string] $AppConfig['shortDescription']
    if ($short.Length -gt 80) {
        throw "shortDescription in config/teams-app.yaml has $($short.Length) characters; at most 80."
    }

    # Scope and details always; each icon only when there is a file for it.
    $arguments = @(
        'app', 'update', $TeamsAppId, '--scopes=personal',
        "--developer=$($AppConfig['developer'])",
        "--short-description=$short",
        "--long-description=$($AppConfig['longDescription'])",
        "--version=$($AppConfig['version'])"
    )
    if ($ColorIconPath) { $arguments += "--color-icon=$ColorIconPath" }
    if ($OutlineIconPath) { $arguments += "--outline-icon=$OutlineIconPath" }
    return $arguments
}

function Get-AccentColorArgumentList {
    <#
    .SYNOPSIS
    Returns the arguments of the teams app manifest update call that sets the accent colour.
    .DESCRIPTION
    teams app update has no option for the accent colour (design §12.4). The CLI
    parses the value after "accentColor=" as JSON, so the colour goes with its
    double quotes. --yes is a global option that --json requires here.
    .PARAMETER TeamsAppId
    The Teams app ID from the environment file.
    .PARAMETER AccentColor
    A colour code: "#" and six hexadecimal digits, such as #4464EE.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $TeamsAppId,
        [Parameter(Mandatory)] [AllowEmptyString()] [string] $AccentColor
    )

    if ($AccentColor -notmatch '^#[0-9A-Fa-f]{6}$') {
        throw "accentColor in config/teams-app.yaml is '$AccentColor'; expected # and six hexadecimal digits, such as #4464EE."
    }
    return [string[]] @('app', 'manifest', 'update', $TeamsAppId, "--set-json=accentColor=""$AccentColor""", '--yes')
}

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
