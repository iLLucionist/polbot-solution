# Pausing an environment: what it holds now, the plan, the text of the plan, the
# second approval and the two actions that stop the expensive parts (design §12.4,
# "Pauzeren en hervatten"). Specific: reads the names from the deployments of
# PolBot and prints the sums of design §16.2.
# Uses Invoke-Az (Cli.psm1), Get-DeploymentOutput (Deployment.psm1) and
# Get-DeployedResourceId (ContainerAppReadiness.psm1).

function Get-PauseTarget {
    <#
    .SYNOPSIS
    Returns what the environment holds now: the Container App with its minimum replicas, and the Search service with its tier.
    .DESCRIPTION
    SearchSku is empty when the Search service is gone, as after an earlier pause.
    The Container App is found among the resources of the deployment app: its name
    is no output (design §12.2).
    .PARAMETER Environment
    The environment key, for example sandbox.
    .PARAMETER Config
    The environment configuration: resourceGroup and subscriptionId.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [string] $Environment,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config
    )

    # Find the Search service by its name from the foundation; an empty list means it is gone.
    $group = '--resource-group', $Config['resourceGroup'], '--subscription', $Config['subscriptionId']
    $searchName = Get-DeploymentOutput -Config $Config -Deployment 'foundation' -Name 'searchServiceName'
    $searchSku = Invoke-Az -Arguments (@('search', 'service', 'list') + $group + @('--query', "[?name=='$searchName'].sku.name | [0]"))

    # Find the Container App among the resources of the app deployment, and its minimum replicas.
    $resources = Invoke-Az -Arguments (@('deployment', 'group', 'show', '--name', 'app') + $group + @('--query', 'properties.outputResources'))
    $appId = Get-DeployedResourceId -OutputResources $resources -ResourceType 'Microsoft.App/containerApps'
    $minReplicas = Invoke-Az -Arguments @('containerapp', 'show', '--ids', $appId, '--query', 'properties.template.scale.minReplicas')

    return [pscustomobject]@{
        Environment       = $Environment
        ResourceGroup     = $Config['resourceGroup']
        Subscription      = $Config['subscriptionId']
        ContainerAppId    = $appId
        MinReplicas       = [int]$minReplicas
        SearchServiceName = $searchName
        SearchSku         = [string]$searchSku
    }
}

function Get-PausePlan {
    <#
    .SYNOPSIS
    Returns the target with what a pause changes: whether the Container App goes to zero replicas and whether Search is deleted.
    .DESCRIPTION
    Search stays when it is gone already, and on the tier free, where it costs
    nothing. The app stays when it runs no replica at rest already. So a second
    pause changes nothing.
    .PARAMETER Target
    What the environment holds now, as Get-PauseTarget returns it.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [pscustomobject] $Target
    )

    $plan = $Target.PSObject.Copy()
    $plan | Add-Member -NotePropertyName ScaleToZero -NotePropertyValue ($Target.MinReplicas -gt 0)
    $plan | Add-Member -NotePropertyName DeleteSearch -NotePropertyValue ($Target.SearchSku -and $Target.SearchSku -ne 'free')
    return $plan
}

function Format-PausePlan {
    <#
    .SYNOPSIS
    Returns the lines that tell the builder what a pause changes, what stays and what it saves.
    .DESCRIPTION
    The sums are the list prices of design §16.2, per month: Search Basic about € 66,
    the warm replica about € 5, and what stays about € 5.
    .PARAMETER Plan
    The plan, as Get-PausePlan returns it.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [pscustomobject] $Plan
    )

    # One line for the Container App.
    $app = Split-Path -Leaf $Plan.ContainerAppId
    $appLine = if ($Plan.ScaleToZero) { "- Container App ${app}: minReplicas $($Plan.MinReplicas) -> 0 (about € 5 a month less)" }
    else { "- Container App ${app}: minReplicas is 0 already; nothing to change" }

    # One line for Search: deleted, gone already, or free and left alone.
    $search = $Plan.SearchServiceName
    $searchLine = if ($Plan.DeleteSearch) { "- Search service ${search} ($($Plan.SearchSku)): delete, with its index (about € 66 a month less)" }
    elseif ($Plan.SearchSku) { "- Search service ${search} (free): costs nothing; it stays" }
    else { "- Search service ${search}: gone already; nothing to delete" }

    return [string[]] @(
        "Pause of environment $($Plan.Environment), resource group $($Plan.ResourceGroup):"
        $appLine
        $searchLine
        'Stays: the registry, Storage, the vault, Foundry, the bot and Log Analytics (about € 5 a month).'
        "Resume with: pwsh ./scripts/deploy.ps1 -Environment $($Plan.Environment)"
    )
}

function Test-PauseConfirmation {
    <#
    .SYNOPSIS
    Returns whether the typed text is exactly the environment name: the second approval of a pause.
    .PARAMETER Typed
    What the builder typed.
    .PARAMETER Environment
    The environment key, for example sandbox.
    #>
    [CmdletBinding()]
    [OutputType([bool])]
    param(
        [AllowEmptyString()] [Parameter(Mandatory)] [string] $Typed,
        [Parameter(Mandatory)] [string] $Environment
    )

    return $Typed -ceq $Environment
}

function Invoke-PausePlan {
    <#
    .SYNOPSIS
    Carries out a pause: first the Container App to zero replicas, then the Search service deleted.
    .DESCRIPTION
    Does only what the plan marks. A scale change is revision-scope, so the app gets
    a new revision with the same image (design §12.4).
    .PARAMETER Plan
    The plan, as Get-PausePlan returns it, after the builder approved it twice.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)] [pscustomobject] $Plan
    )

    # The Container App first: no replica runs while nobody asks a question.
    if ($Plan.ScaleToZero) {
        $null = Invoke-Az -Arguments @('containerapp', 'update', '--ids', $Plan.ContainerAppId, '--min-replicas', '0')
    }

    # Then Search, with its index and the roles on its scope.
    if ($Plan.DeleteSearch) {
        $null = Invoke-Az -Arguments @(
            'search', 'service', 'delete', '--name', $Plan.SearchServiceName,
            '--resource-group', $Plan.ResourceGroup, '--subscription', $Plan.Subscription, '--yes'
        )
    }
}
