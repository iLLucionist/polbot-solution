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
