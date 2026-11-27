# The readiness check after a rollout: list the indexes of a Search service and
# embed one text, each with the Entra token of whoever runs az, and retry while new
# roles propagate (design §7.2, §12.4, §14.1). Generic: knows the data plane of
# Search and Azure OpenAI, nothing of PolBot.
# Uses Invoke-Az (Cli.psm1).

function Get-IndexListRequest {
    <#
    .SYNOPSIS
    Returns the az arguments that count the indexes of a Search service with an Entra token.
    .PARAMETER SearchEndpoint
    Address of the service, such as https://<name>.search.windows.net.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $SearchEndpoint
    )

    # az rest asks a token for the resource; the latest GA version of the data plane API.
    return [string[]] @(
        'rest', '--method', 'get',
        '--url', "$($SearchEndpoint.TrimEnd('/'))/indexes?api-version=2026-10-01",
        '--resource', 'https://search.azure.com',
        '--query', 'length(value)'
    )
}

function Get-EmbeddingRequest {
    <#
    .SYNOPSIS
    Returns the az arguments that embed one short text through the v1 API of Azure OpenAI with an Entra token.
    .DESCRIPTION
    The v1 API takes the deployment name as model and needs no api-version. The
    answer is cut to the length of the vector, so no numbers are printed.
    .PARAMETER OpenAiEndpoint
    Address of the Azure OpenAI endpoints, such as https://<name>.openai.azure.com/.
    .PARAMETER Deployment
    Name of the embedding deployment.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $OpenAiEndpoint,
        [Parameter(Mandatory)] [string] $Deployment
    )

    $body = ConvertTo-Json -Compress -InputObject @{ model = $Deployment; input = 'readiness check' }
    return [string[]] @(
        'rest', '--method', 'post',
        '--url', "$($OpenAiEndpoint.TrimEnd('/'))/openai/v1/embeddings",
        '--resource', 'https://cognitiveservices.azure.com',
        '--headers', 'Content-Type=application/json',
        '--body', $body,
        '--query', 'length(data[0].embedding)'
    )
}

function Invoke-ReadinessCheck {
    <#
    .SYNOPSIS
    Lists the Search indexes and embeds one text, each retried until its role works; returns the index count and the vector length.
    .DESCRIPTION
    A role that was just granted can take 5 to 10 minutes to work (design §7.2):
    each call is tried up to ten times, a minute apart. A call that still fails
    stops the check with the error of Invoke-Az.
    .PARAMETER SearchEndpoint
    Address of the Search service.
    .PARAMETER OpenAiEndpoint
    Address of the Azure OpenAI endpoints of the Foundry resource.
    .PARAMETER EmbeddingDeployment
    Name of the embedding deployment.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [string] $SearchEndpoint,
        [Parameter(Mandatory)] [string] $OpenAiEndpoint,
        [Parameter(Mandatory)] [string] $EmbeddingDeployment
    )

    $retry = @{ Attempts = 10; DelaySeconds = 60 }
    $indexCount = Invoke-Az -Arguments (Get-IndexListRequest -SearchEndpoint $SearchEndpoint) @retry
    $vectorLength = Invoke-Az -Arguments (Get-EmbeddingRequest -OpenAiEndpoint $OpenAiEndpoint -Deployment $EmbeddingDeployment) @retry
    return [pscustomobject]@{ IndexCount = $indexCount; VectorLength = $vectorLength }
}
