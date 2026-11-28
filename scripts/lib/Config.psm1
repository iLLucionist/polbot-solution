# Reading and validating the configuration of PolBot: config/naming.yaml,
# config/environments/<env>.yaml and config/application.yaml (design §12.1, §12.2).
# Specific: knows the keys that Bicep and the scripts read. Length and characters of a name per type are
# checked later, in the config validation of M0-afronding (design §12.2).
# Uses no other module.

function Get-ConfigFile {
    <#
    .SYNOPSIS
    Returns the content of one YAML file under config/, keys in the order of the file.
    .PARAMETER Path
    The path below config/, such as naming.yaml or environments/sandbox.yaml.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [string] $Path
    )

    $fullPath = Join-Path $PSScriptRoot "../../config/$Path"
    if (-not (Test-Path $fullPath)) { throw "config/$Path not found." }
    return Get-Content $fullPath -Raw | ConvertFrom-Yaml -Ordered
}

function Get-ResourceFormError {
    <#
    .SYNOPSIS
    Returns what is wrong with the naming form of one resource type; nothing when the form is complete.
    .PARAMETER Type
    The key of the type under resourceTypes, such as keyVault.
    .PARAMETER Form
    Its value: abbreviation, separated and uniqueSuffix (design §12.2).
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Type,
        [AllowNull()] [object] $Form
    )

    # The three values of the form, each of its own kind.
    if ($Form -isnot [System.Collections.IDictionary]) { return "resourceTypes.$Type has no abbreviation, separated and uniqueSuffix" }
    if ($Form['abbreviation'] -isnot [string] -or -not $Form['abbreviation']) { "resourceTypes.$Type.abbreviation is missing or empty" }
    foreach ($key in 'separated', 'uniqueSuffix') {
        if ($Form[$key] -isnot [bool]) { "resourceTypes.$Type.$key is not true or false" }
    }

    # The suffix is computed from the ID of the resource group itself (design §12.2).
    if ($Type -eq 'resourceGroup' -and $Form['uniqueSuffix'] -eq $true) {
        'resourceTypes.resourceGroup.uniqueSuffix is true; a resource group cannot have a suffix'
    }
}

function Get-NamingConfigError {
    <#
    .SYNOPSIS
    Returns what is wrong in the content of config/naming.yaml; nothing when it is valid.
    .DESCRIPTION
    Checks what Bicep and the scripts rely on: the maps resourceTypes, environments,
    regions and regionProposals; the form of every resource type, with resourceGroup
    among them and without a suffix; and the three region proposals, each a key of
    regions (design §12.2; N-11).
    .PARAMETER Naming
    The content of config/naming.yaml.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Naming
    )

    # The maps the checks below read; without them there is nothing more to check.
    $missing = foreach ($map in 'resourceTypes', 'environments', 'regions', 'regionProposals') {
        if ($Naming[$map] -isnot [System.Collections.IDictionary]) { "$map is missing" }
    }
    if ($missing) { return $missing }

    # The form of every resource type; init-environment.ps1 needs the one of the resource group.
    $types = $Naming['resourceTypes']
    if (-not $types.Contains('resourceGroup')) { 'resourceTypes.resourceGroup is missing' }
    foreach ($type in $types.Keys) { Get-ResourceFormError -Type $type -Form $types[$type] }

    # The proposals of init-environment.ps1, each a region with a code.
    foreach ($key in 'primaryRegion', 'aiRegion', 'searchRegion') {
        $region = $Naming['regionProposals'][$key]
        if (-not $region -or -not $Naming['regions'].Contains($region)) { "regionProposals.$key '$region' is not a key of regions" }
    }
}

function Get-NamingConfig {
    <#
    .SYNOPSIS
    Returns the content of config/naming.yaml after checking it; stops with every problem at once.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param()

    $naming = Get-ConfigFile -Path 'naming.yaml'
    $problems = @(Get-NamingConfigError -Naming $naming)
    if ($problems) { throw "config/naming.yaml is not valid: $($problems -join '; ')." }
    return $naming
}

function Get-EnvironmentConfigError {
    <#
    .SYNOPSIS
    Returns what is wrong in the content of config/environments/<env>.yaml; nothing when it is valid.
    .DESCRIPTION
    Checks the keys that Bicep and the scripts read. Most need a value; 0 and false
    count as a value. botClientId and teamsAppId stay empty until teams app create
    (design §12.4), so those two only need to be there. allowedUserObjectIds must
    be a list: an empty list lets everyone in the tenant in, a missing setting is a
    start error (design §7.3, §17), so a key without a value is refused.
    .PARAMETER Config
    The content of the environment file.
    .PARAMETER Naming
    The content of config/naming.yaml.
    .PARAMETER Environment
    The environment key, for example sandbox.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Naming,
        [Parameter(Mandatory)] [string] $Environment
    )

    # The environment needs a code, or no name can be made for it.
    if (-not $Naming['environments'].Contains($Environment)) { "environment '$Environment' has no code under environments in config/naming.yaml" }

    # The keys that need a value, the ones that may be empty, and the allowlist.
    $filled = 'tenantId', 'subscriptionId', 'resourceGroup', 'builderObjectId', 'primaryRegion', 'aiRegion', 'searchRegion',
    'searchSku', 'searchIndexName', 'appLogRetentionDays', 'cpu', 'memory', 'minReplicas', 'maxReplicas', 'corpusPath'
    foreach ($key in $filled) {
        if ($null -eq $Config[$key] -or '' -eq $Config[$key]) { "$key is missing or empty" }
    }
    foreach ($key in 'botClientId', 'teamsAppId') {
        if (-not $Config.Contains($key)) { "$key is missing" }
    }
    if ($Config['allowedUserObjectIds'] -isnot [System.Collections.IList]) { 'allowedUserObjectIds is not a list' }

    # Each region needs a code, or no name can be made for what stands there.
    foreach ($key in 'primaryRegion', 'aiRegion', 'searchRegion') {
        $region = $Config[$key]
        if ($region -and -not $Naming['regions'].Contains($region)) { "$key '$region' has no code under regions in config/naming.yaml" }
    }
}

function Get-EnvironmentConfig {
    <#
    .SYNOPSIS
    Returns the content of config/environments/<env>.yaml after checking it, keys in the order of the file.
    .PARAMETER Environment
    The environment key, for example sandbox.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [string] $Environment
    )

    # The file exists once init-environment.ps1 has run for this environment.
    $path = "environments/$Environment.yaml"
    if (-not (Test-Path (Join-Path $PSScriptRoot "../../config/$path"))) {
        throw "config/$path not found; run scripts/init-environment.ps1 first."
    }

    # Check it against the naming rules; stop with every problem at once.
    $config = Get-ConfigFile -Path $path
    $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingConfig) -Environment $Environment)
    if ($problems) { throw "config/$path is not valid: $($problems -join '; ')." }
    return $config
}

function Get-ApplicationConfigError {
    <#
    .SYNOPSIS
    Returns what is wrong in the content of config/application.yaml for a rollout; nothing when it is valid.
    .DESCRIPTION
    Checks the keys that foundation.bicep and app.bicep read: the models and the two
    time limits that make the grace period. Each needs a value. Azure would otherwise
    refuse a missing capacity only at the model deployment (N-17). The app checks the
    rest of the file itself when it starts (design §12.1).
    .PARAMETER Config
    The content of config/application.yaml.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config
    )

    $filled = 'chatModel', 'chatModelVersion', 'chatDeploymentType', 'chatCapacity',
    'embeddingModel', 'embeddingModelVersion', 'embeddingDeploymentType', 'embeddingCapacity',
    'turnTimeoutSeconds', 'finalMessageTimeoutSeconds'
    foreach ($key in $filled) {
        if ($null -eq $Config[$key] -or '' -eq $Config[$key]) { "$key is missing or empty" }
    }
}

function Get-ApplicationConfig {
    <#
    .SYNOPSIS
    Returns the content of config/application.yaml after checking it; stops with every problem at once.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param()

    $config = Get-ConfigFile -Path 'application.yaml'
    $problems = @(Get-ApplicationConfigError -Config $config)
    if ($problems) { throw "config/application.yaml is not valid: $($problems -join '; ')." }
    return $config
}
