# Creating and completing config/environments/<env>.yaml, for init-environment.ps1,
# switch-region.ps1 and register-bot.ps1 (design §12.4). Specific: proposes the
# resource group name from config/naming.yaml, the one place where a script applies
# the naming rules (design §12.2).
# Uses no other module.

function Get-ResourceGroupName {
    <#
    .SYNOPSIS
    Returns the proposed resource group name of an environment, from the naming rules.
    .PARAMETER Naming
    The content of config/naming.yaml.
    .PARAMETER Environment
    The environment key, for example sandbox.
    .PARAMETER Region
    The Azure region of the group, for example westeurope.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Naming,
        [Parameter(Mandatory)] [string] $Environment,
        [Parameter(Mandatory)] [string] $Region
    )

    # Both codes must exist, or the name gets an empty part.
    $environmentCode = $Naming.environments[$Environment]
    $regionCode = $Naming.regions[$Region]
    if (-not $environmentCode) { throw "Environment '$Environment' has no code in config/naming.yaml." }
    if (-not $regionCode) { throw "Region '$Region' has no code in config/naming.yaml." }

    # The form of the name comes from the type, as in infra/modules/naming.bicep (design §12.2).
    # A suffix cannot be: it is computed from the ID of the group this name is for.
    $form = $Naming.resourceTypes.resourceGroup
    if ($form.uniqueSuffix) { throw 'resourceGroup has uniqueSuffix: true in config/naming.yaml; a resource group cannot have a suffix.' }

    # Abbreviation, workload, environment, region and instance, as in rg-polbot-poc-weu-01.
    $parts = $form.abbreviation, $Naming.workload, $environmentCode, $regionCode, $Naming.instance
    return $parts -join ($form.separated ? $Naming.separator : '')
}

function Get-RegionConfig {
    <#
    .SYNOPSIS
    Returns the regions and resource group name of an environment that moves to another primary region.
    .DESCRIPTION
    The AI and Search regions keep their current value unless new ones are given.
    The group name follows the new primary region, by the naming rules.
    .PARAMETER Naming
    The content of config/naming.yaml.
    .PARAMETER Current
    The current environment configuration.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Naming,
        [Parameter(Mandatory)] [string] $Environment,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Current,
        [Parameter(Mandatory)] [string] $PrimaryRegion,
        [string] $AiRegion,
        [string] $SearchRegion
    )

    return [ordered]@{
        primaryRegion = $PrimaryRegion
        aiRegion      = $AiRegion ? $AiRegion : $Current['aiRegion']
        searchRegion  = $SearchRegion ? $SearchRegion : $Current['searchRegion']
        resourceGroup = Get-ResourceGroupName -Naming $Naming -Environment $Environment -Region $PrimaryRegion
    }
}

function Get-EnvironmentStartValue {
    <#
    .SYNOPSIS
    Returns the start values of a new environment for what Bicep and the app read, which init-environment.ps1 writes without asking.
    .DESCRIPTION
    The values of design §12.4: Search Basic (§18.1), one replica (§6, keuze 10),
    the allowlist holding the builder only (§7.3). The builder changes them in the
    file afterwards; a filled value stays.
    .PARAMETER BuilderObjectId
    The object ID of the signed-in builder.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [string] $BuilderObjectId
    )

    return [ordered]@{
        allowedUserObjectIds = @($BuilderObjectId)
        searchSku            = 'basic'
        searchIndexName      = 'polbot-corpus'
        minReplicas          = 1
        maxReplicas          = 1
        cpu                  = '0.25'
        memory               = '0.5Gi'
        appLogRetentionDays  = 30
    }
}

function Test-EmptyValue {
    <#
    .SYNOPSIS
    Returns whether a value in an environment file is empty: missing, null or an empty string.
    .DESCRIPTION
    0, false and an empty list are values: an empty allowlist lets everyone in the
    tenant in (design §7.3).
    .PARAMETER Value
    The value to look at.
    #>
    [CmdletBinding()]
    [OutputType([bool])]
    param(
        [AllowNull()] [object] $Value
    )

    return $null -eq $Value -or ($Value -is [string] -and $Value -eq '')
}

function ConvertTo-EnvironmentYaml {
    <#
    .SYNOPSIS
    Returns the YAML content of an environment file: the current values, completed with the new ones.
    .DESCRIPTION
    A new value fills a key that is missing, null or an empty string; 0, false and
    an empty list stay. With -Force it also replaces a filled key, but an empty new
    value never erases one: botClientId and teamsAppId keep what unit D wrote. Keys
    that only the current file has stay as they are.
    .PARAMETER Current
    The content of the existing environment file; empty for a new file.
    .PARAMETER Values
    The values this run determined, in the order a new file lists them.
    .PARAMETER Force
    Replace filled values as well.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [AllowEmptyCollection()] [System.Collections.IDictionary] $Current,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Values,
        [switch] $Force
    )

    # Start from the current file, in its own order.
    $config = [ordered]@{}
    foreach ($key in $Current.Keys) { $config[$key] = $Current[$key] }

    # Fill what is open; with -Force, replace with every value that is not empty.
    foreach ($key in $Values.Keys) {
        if ((Test-EmptyValue -Value $config[$key]) -or ($Force -and $Values[$key])) { $config[$key] = $Values[$key] }
    }

    return ConvertTo-Yaml $config
}

function Read-Choice {
    <#
    .SYNOPSIS
    Returns the value of one choice: the parameter, the current value, or the builder's answer.
    .DESCRIPTION
    The question is asked only when no parameter gives the value and the current file
    has none, or -Force asks to replace it. An empty answer takes the proposal.
    .PARAMETER Given
    The value passed as a script parameter; empty when not passed.
    .PARAMETER Current
    The value in the existing environment file; empty when missing.
    #>
    [CmdletBinding()]
    [OutputType([string], [object])]
    param(
        [Parameter(Mandatory)] [string] $Question,
        [Parameter(Mandatory)] [string] $Proposal,
        [string] $Given,
        [object] $Current,
        [switch] $Force
    )

    # A parameter answers without asking; a filled value stays unless -Force.
    if ($Given) { return $Given }
    if ($Current -and -not $Force) { return $Current }

    # Ask, with the proposal as the default answer.
    $answer = Read-Host "$Question [$Proposal]"
    return $answer ? $answer : $Proposal
}
