BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"

    # What Bicep knows in these tests.
    $script:known = @{
        PrincipalKeys = @('orchestrator-mi', 'builder')
        ScopeKeys     = @('search', 'key-vault')
        RoleNames     = @('Search Index Data Reader', 'Key Vault Secrets Officer')
        Environments  = @('sandbox', 'production')
    }

    # One row of the CSV, as Import-Csv gives it.
    function Get-RowFixture([string] $Principal = 'orchestrator-mi', [string] $Scope = 'search', [string] $Role = 'Search Index Data Reader', [string] $Environments = '*') {
        [pscustomobject]@{ principalKey = $Principal; scopeKey = $Scope; roleDefinition = $Role; environments = $Environments; justification = 'made up' }
    }
}

Describe 'Get-AssignmentError' {
    It 'finds nothing wrong in rows with known values' {
        $rows = @((Get-RowFixture), (Get-RowFixture -Principal 'builder' -Scope 'key-vault' -Role 'Key Vault Secrets Officer' -Environments 'sandbox'))

        $problems = @(Get-AssignmentError -Rows $rows @known)

        $problems | Should -BeNullOrEmpty
    }

    It 'names an unknown scopeKey with its row in the file' {
        $rows = @((Get-RowFixture), (Get-RowFixture -Scope 'serch'))

        $problems = @(Get-AssignmentError -Rows $rows @known)

        $problems | Should -Be @("row 3: unknown scopeKey 'serch'")
    }

    It 'names an unknown principalKey' {
        $problems = @(Get-AssignmentError -Rows @(Get-RowFixture -Principal 'corpus-job-mi') @known)

        $problems | Should -Be @("row 2: unknown principalKey 'corpus-job-mi'")
    }

    It 'names a role that is not in the table of rbac.bicep' {
        $problems = @(Get-AssignmentError -Rows @(Get-RowFixture -Role 'Search Index Dta Reader') @known)

        $problems | Should -Be @("row 2: unknown roleDefinition 'Search Index Dta Reader'")
    }

    It 'names an environment without a code' {
        $problems = @(Get-AssignmentError -Rows @(Get-RowFixture -Environments 'staging') @known)

        $problems | Should -Be @("row 2: unknown environments 'staging'")
    }

    It 'names every problem of a row' {
        $problems = @(Get-AssignmentError -Rows @(Get-RowFixture -Principal 'x' -Scope 'y' -Role 'z' -Environments 'w') @known)

        $problems.Count | Should -Be 4
    }

    It 'finds nothing wrong in no rows' {
        $problems = @(Get-AssignmentError -Rows @() @known)

        $problems | Should -BeNullOrEmpty
    }

    It 'knows every role of the CSV of the repository from the table in rbac.bicep' {
        $rows = @(Import-Csv "$PSScriptRoot/../../config/rbac/assignments.csv")
        $roleNames = @(Get-RoleDefinitionName)

        $unknown = @($rows.roleDefinition | Where-Object { $_ -notin $roleNames })

        $unknown | Should -BeNullOrEmpty
    }
}

Describe 'Select-Assignment' {
    It 'keeps the rows for all environments and for this one' {
        $rows = @((Get-RowFixture -Environments '*'), (Get-RowFixture -Environments 'sandbox'), (Get-RowFixture -Environments 'production'))

        $selected = @(Select-Assignment -Rows $rows -Environment 'sandbox')

        $selected.Count | Should -Be 2
    }

    It 'keeps only the columns foundation.bicep reads' {
        $selected = @(Select-Assignment -Rows @(Get-RowFixture) -Environment 'sandbox')

        $selected[0].PSObject.Properties.Name | Should -Be @('principalKey', 'scopeKey', 'roleDefinition')
    }

    It 'gives nothing when no row applies' {
        $selected = @(Select-Assignment -Rows @(Get-RowFixture -Environments 'production') -Environment 'sandbox')

        $selected | Should -BeNullOrEmpty
    }
}

Describe 'Test-BuilderAssignment' {
    It 'is true for a file with a builder row' {
        $path = Join-Path $TestDrive 'assignments.json'
        Set-Content $path '[{"principalKey": "orchestrator-mi", "scopeKey": "search", "roleDefinition": "r"}, {"principalKey": "builder", "scopeKey": "search", "roleDefinition": "r"}]'

        $applies = Test-BuilderAssignment -Path $path

        $applies | Should -BeTrue
    }

    It 'is false for a file without a builder row' {
        $path = Join-Path $TestDrive 'assignments.json'
        Set-Content $path '[{"principalKey": "orchestrator-mi", "scopeKey": "search", "roleDefinition": "r"}]'

        $applies = Test-BuilderAssignment -Path $path

        $applies | Should -BeFalse
    }

    It 'is false for a file without rows' {
        $path = Join-Path $TestDrive 'assignments.json'
        Set-Content $path '[]'

        $applies = Test-BuilderAssignment -Path $path

        $applies | Should -BeFalse
    }
}

# deploy-foundation.ps1 checks the CSV against two lists that must stay equal to what
# foundation.bicep resolves (design §12.3, N-17). Both sides are read as text.
Describe 'The keys of deploy-foundation.ps1' {
    BeforeAll {
        # The values assigned to a variable of the script, read with the PowerShell parser.
        $script:ast = [System.Management.Automation.Language.Parser]::ParseFile("$PSScriptRoot/../../scripts/deploy-foundation.ps1", [ref]$null, [ref]$null)
        function Get-ScriptList([string] $Name) {
            $isAssignment = { param($node) $node -is [System.Management.Automation.Language.AssignmentStatementAst] -and "$($node.Left)" -eq "`$$Name" }
            $assignment = $script:ast.Find($isAssignment, $true)
            $assignment.Right.FindAll({ param($node) $node -is [System.Management.Automation.Language.StringConstantExpressionAst] }, $true).Value
        }

        $script:foundation = Get-Content "$PSScriptRoot/../../infra/foundation.bicep" -Raw
    }

    It 'lists the scope keys that foundation.bicep hands to its modules' {
        $handed = [regex]::Matches($foundation, "roleAssignmentsFor\(assignments, '([\w-]+)'") | ForEach-Object { $_.Groups[1].Value }

        $listed = Get-ScriptList -Name 'scopeKeys'

        ($listed | Sort-Object) | Should -Be ($handed | Sort-Object)
    }

    It 'lists the principal keys that foundation.bicep resolves' {
        $resolved = [regex]::Matches($foundation, "(?m)^\s+'?([\w-]+)'?: \{ principalId:") | ForEach-Object { $_.Groups[1].Value }

        $listed = Get-ScriptList -Name 'principalKeys'

        ($listed | Sort-Object) | Should -Be ($resolved | Sort-Object)
    }
}
