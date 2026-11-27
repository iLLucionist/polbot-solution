# The file .local/outputs.<env>.json: the deployment outputs and the values of an
# environment that the corpus tool, polbot-eval and the local orchestrator read
# (design §12.1, §12.2). Specific. The file is not in Git.
# Uses no other module.

function ConvertFrom-DeploymentOutput {
    <#
    .SYNOPSIS
    Returns the outputs of a deployment as names and values, from properties.outputs as az returns it.
    .PARAMETER Outputs
    properties.outputs of a deployment; empty for a template without outputs.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [AllowNull()] [object] $Outputs
    )

    $values = [ordered]@{}
    if ($Outputs) {
        foreach ($output in $Outputs.PSObject.Properties) { $values[$output.Name] = $output.Value.value }
    }
    return $values
}

function Get-LocalAppValue {
    <#
    .SYNOPSIS
    Returns the values of an environment that the local app needs next to the deployment outputs.
    .DESCRIPTION
    The tenant ID, the builder's object ID (the dev principal of /v1/chat), the
    allowlist and the index name (design §12.1, §5.2). The allowlist goes through
    as it is: Get-EnvironmentConfig has checked that it is a list.
    .PARAMETER Config
    The environment configuration.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config
    )

    return [ordered]@{
        tenantId             = $Config['tenantId']
        builderObjectId      = $Config['builderObjectId']
        allowedUserObjectIds = $Config['allowedUserObjectIds']
        searchIndexName      = $Config['searchIndexName']
    }
}

function Merge-LocalOutput {
    <#
    .SYNOPSIS
    Returns the content of the outputs file with the given sections replaced and every other section kept.
    .DESCRIPTION
    A section is replaced whole, so an output that has left a template does not linger.
    .PARAMETER Current
    The content of the file so far; empty before the first deployment.
    .PARAMETER Sections
    The sections this run writes, by name.
    #>
    [CmdletBinding()]
    [OutputType([System.Collections.Specialized.OrderedDictionary])]
    param(
        [Parameter(Mandatory)] [AllowEmptyCollection()] [System.Collections.IDictionary] $Current,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Sections
    )

    $merged = [ordered]@{}
    foreach ($name in $Current.Keys) { $merged[$name] = $Current[$name] }
    foreach ($name in $Sections.Keys) { $merged[$name] = $Sections[$name] }
    return $merged
}

function Save-LocalOutput {
    <#
    .SYNOPSIS
    Writes the outputs of one deployment and the local values of the environment to .local/outputs.<env>.json; returns its path.
    .DESCRIPTION
    The file has one section per deployment, foundation and app, and a section
    environment. This run replaces the section of its deployment and the section
    environment; the section of the other deployment stays as an earlier run wrote it.
    .PARAMETER Environment
    The environment key, for example sandbox.
    .PARAMETER Config
    The environment configuration.
    .PARAMETER Deployment
    The name of the deployment, foundation or app.
    .PARAMETER Outputs
    properties.outputs of that deployment, as az returns it.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Environment,
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config,
        [Parameter(Mandatory)] [string] $Deployment,
        [AllowNull()] [object] $Outputs
    )

    # Read what an earlier run wrote; the first run starts empty.
    $relativePath = ".local/outputs.$Environment.json"
    $path = Join-Path $PSScriptRoot "../../$relativePath"
    $current = (Test-Path $path) ? (Get-Content $path -Raw | ConvertFrom-Json -AsHashtable) : [ordered]@{}

    # Replace the section of this deployment and the values of the environment.
    $sections = [ordered]@{
        environment = Get-LocalAppValue -Config $Config
        $Deployment = ConvertFrom-DeploymentOutput -Outputs $Outputs
    }
    $content = Merge-LocalOutput -Current $current -Sections $sections

    # Write it; .local/ is in .gitignore.
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force
    ConvertTo-Json $content -Depth 5 | Set-Content -Path $path
    return $relativePath
}
