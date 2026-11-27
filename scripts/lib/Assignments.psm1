# The roles of config/rbac/assignments.csv: check that Bicep knows every value
# and write the rows of one environment to infra/.generated/assignments.json,
# which foundation.bicep reads (design §12.1, §12.3). Specific.
# Uses Invoke-Az (Cli.psm1).

function Get-AssignmentError {
    <#
    .SYNOPSIS
    Returns one line per unknown value in the rows of assignments.csv; nothing when every value is known.
    .DESCRIPTION
    Known means that Bicep can use it (design §12.3). The check catches above all a
    silent fault: no module picks up a row with an unknown scopeKey, so its role
    would not be granted and nothing would say so. Rows are counted as in the
    file, the header being row 1.
    .PARAMETER Rows
    The rows of the file, as Import-Csv returns them.
    .PARAMETER PrincipalKeys
    The principal keys foundation.bicep resolves.
    .PARAMETER ScopeKeys
    The scope keys a module of foundation.bicep picks up.
    .PARAMETER RoleNames
    The role names in the table of infra/modules/rbac.bicep.
    .PARAMETER Environments
    The environment keys of config/naming.yaml; a row may also name * for all.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [AllowEmptyCollection()] [object[]] $Rows,
        [Parameter(Mandatory)] [string[]] $PrincipalKeys,
        [Parameter(Mandatory)] [string[]] $ScopeKeys,
        [Parameter(Mandatory)] [string[]] $RoleNames,
        [Parameter(Mandatory)] [string[]] $Environments
    )

    $number = 1
    foreach ($row in $Rows) {
        $number++
        if ($row.principalKey -notin $PrincipalKeys) { "row ${number}: unknown principalKey '$($row.principalKey)'" }
        if ($row.scopeKey -notin $ScopeKeys) { "row ${number}: unknown scopeKey '$($row.scopeKey)'" }
        if ($row.roleDefinition -notin $RoleNames) { "row ${number}: unknown roleDefinition '$($row.roleDefinition)'" }
        if ($row.environments -ne '*' -and $row.environments -notin $Environments) { "row ${number}: unknown environments '$($row.environments)'" }
    }
}

function Select-Assignment {
    <#
    .SYNOPSIS
    Returns the rows of assignments.csv that apply to one environment, with only the columns foundation.bicep reads.
    .PARAMETER Rows
    The rows of the file, as Import-Csv returns them.
    .PARAMETER Environment
    The environment key, for example sandbox.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)] [AllowEmptyCollection()] [object[]] $Rows,
        [Parameter(Mandatory)] [string] $Environment
    )

    foreach ($row in $Rows) {
        if ($row.environments -eq '*' -or $row.environments -eq $Environment) {
            [pscustomobject]@{ principalKey = $row.principalKey; scopeKey = $row.scopeKey; roleDefinition = $row.roleDefinition }
        }
    }
}

function Get-RoleDefinitionName {
    <#
    .SYNOPSIS
    Returns the role names in the table of infra/modules/rbac.bicep, the one list of roles Bicep can grant.
    .DESCRIPTION
    Compiles rbac.bicep on this machine, without Azure, and reads its exported
    variable roleDefinitionIds (design §12.3).
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param()

    $template = Invoke-Az -Arguments 'bicep', 'build', '--file', (Join-Path $PSScriptRoot '../../infra/modules/rbac.bicep'), '--stdout'
    return $template.variables.roleDefinitionIds.PSObject.Properties.Name
}

function Export-AssignmentFile {
    <#
    .SYNOPSIS
    Checks config/rbac/assignments.csv and writes the rows of one environment to infra/.generated/assignments.json; returns its path.
    .DESCRIPTION
    An unknown value stops it before anything is written, with every problem at
    once. The file is written also under a script's -WhatIf: az bicep build and
    what-if of foundation.bicep need it from C02 on (design §12.1). It is a build
    artefact and not in Git.
    .PARAMETER Environment
    The environment key, for example sandbox.
    .PARAMETER PrincipalKeys
    The principal keys foundation.bicep resolves.
    .PARAMETER ScopeKeys
    The scope keys a module of foundation.bicep picks up.
    .PARAMETER Environments
    The environment keys of config/naming.yaml.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Environment,
        [Parameter(Mandatory)] [string[]] $PrincipalKeys,
        [Parameter(Mandatory)] [string[]] $ScopeKeys,
        [Parameter(Mandatory)] [string[]] $Environments
    )

    # Check the environment and every row against what Bicep knows.
    if ($Environment -notin $Environments) { throw "Environment '$Environment' has no code under environments in config/naming.yaml." }
    $rows = @(Import-Csv (Join-Path $PSScriptRoot '../../config/rbac/assignments.csv'))
    $check = @{ PrincipalKeys = $PrincipalKeys; ScopeKeys = $ScopeKeys; RoleNames = @(Get-RoleDefinitionName); Environments = $Environments }
    $problems = @(Get-AssignmentError -Rows $rows @check)
    if ($problems) { throw "config/rbac/assignments.csv: $($problems -join '; ')." }

    # Write the rows of this environment as a JSON array, even when it holds one row.
    $relativePath = 'infra/.generated/assignments.json'
    $path = Join-Path $PSScriptRoot "../../$relativePath"
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force -WhatIf:$false
    ConvertTo-Json @(Select-Assignment -Rows $rows -Environment $Environment) -Depth 3 | Set-Content -Path $path -WhatIf:$false
    return $relativePath
}

function Test-BuilderAssignment {
    <#
    .SYNOPSIS
    Returns true when an assignment file holds a row for the builder.
    .DESCRIPTION
    The builder rows apply to a local rollout only (design §12.3); without them the
    builder has no data role, and the readiness check that uses the builder's token
    is skipped.
    .PARAMETER Path
    The file Export-AssignmentFile wrote.
    #>
    [CmdletBinding()]
    [OutputType([bool])]
    param(
        [Parameter(Mandatory)] [string] $Path
    )

    $rows = @(Get-Content $Path -Raw | ConvertFrom-Json)
    return 'builder' -in $rows.principalKey
}
