# The resource group of an environment and the outputs of its deployments
# (design §12.2, §12.4). Specific: takes resourceGroup, primaryRegion and
# subscriptionId from the environment configuration.
# Uses Invoke-Az (Cli.psm1).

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
