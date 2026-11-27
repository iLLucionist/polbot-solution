BeforeAll {
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psm1" -Force
}

Describe 'Get-AzCommandName' {
    It 'keeps the command and drops the options' {
        $name = Get-AzCommandName -Arguments 'group', 'create', '--name', 'rg-x', '--location', 'westeurope'

        $name | Should -Be 'group create'
    }

    It 'keeps a command without options whole' {
        $name = Get-AzCommandName -Arguments 'account', 'show'

        $name | Should -Be 'account show'
    }
}

Describe 'Invoke-Az' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'returns the JSON output as objects' {
        Mock az { $global:LASTEXITCODE = 0; '{"location": "westeurope"}' } -ModuleName PolBot

        $result = Invoke-Az -Arguments 'group', 'show', '--name', 'rg-x'

        $result.location | Should -Be 'westeurope'
    }

    It 'returns nothing for a command that prints nothing' {
        Mock az { $global:LASTEXITCODE = 0 } -ModuleName PolBot

        $result = Invoke-Az -Arguments 'group', 'delete', '--name', 'rg-x', '--yes'

        $result | Should -BeNullOrEmpty
    }

    It 'names the failed command without its option values' {
        Mock az { $global:LASTEXITCODE = 3 } -ModuleName PolBot

        $call = { Invoke-Az -Arguments 'keyvault', 'secret', 'set', '--value', 'not-a-real-secret' }

        $call | Should -Throw -ExpectedMessage 'az keyvault secret set failed with exit code 3.'
    }
}

Describe 'Initialize-ResourceGroup' {
    BeforeAll {
        $script:config = [ordered]@{
            resourceGroup  = 'rg-polbot-poc-neu-01'
            primaryRegion  = 'northeurope'
            subscriptionId = '00000000-0000-0000-0000-000000000001'
        }
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'creates a missing group in the primary region' {
        Mock az { $global:LASTEXITCODE = 0; ($args[1] -eq 'exists') ? 'false' : '{}' } -ModuleName PolBot

        $created = Initialize-ResourceGroup -Config $config

        $created | Should -BeTrue
        Should -Invoke az -ModuleName PolBot -Times 1 -ParameterFilter { $args[1] -eq 'create' -and $args -contains 'northeurope' }
    }

    It 'leaves an existing group alone' {
        Mock az { $global:LASTEXITCODE = 0; ($args[1] -eq 'exists') ? 'true' : '{}' } -ModuleName PolBot

        $created = Initialize-ResourceGroup -Config $config

        $created | Should -BeFalse
        Should -Invoke az -ModuleName PolBot -Times 0 -ParameterFilter { $args[1] -eq 'create' }
    }
}

Describe 'Get-EnvironmentConfig' {
    It 'tells to run init-environment when the file is missing' {
        $call = { Get-EnvironmentConfig -Environment 'no-such-environment' }

        $call | Should -Throw -ExpectedMessage '*run scripts/init-environment.ps1 first*'
    }
}

Describe 'Get-DeploymentOutput' {
    BeforeAll {
        $script:config = [ordered]@{
            resourceGroup  = 'rg-polbot-poc-neu-01'
            subscriptionId = '00000000-0000-0000-0000-000000000001'
        }
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'returns the value of the named output' {
        Mock az { $global:LASTEXITCODE = 0; '{"registryName": {"type": "String", "value": "crpolbotpocneu01abc123"}}' } -ModuleName PolBot

        $value = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName'

        $value | Should -Be 'crpolbotpocneu01abc123'
        Should -Invoke az -ModuleName PolBot -Times 1 -ParameterFilter { $args -contains 'foundation' -and $args -contains 'rg-polbot-poc-neu-01' }
    }

    It 'tells to deploy again when the output is missing' {
        Mock az { $global:LASTEXITCODE = 0; '{"other": {"type": "String", "value": "x"}}' } -ModuleName PolBot

        $call = { Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName' }

        $call | Should -Throw -ExpectedMessage 'Deployment foundation has no output registryName; deploy it again first.'
    }

    It 'tells to deploy again when the deployment has no outputs' {
        Mock az { $global:LASTEXITCODE = 0 } -ModuleName PolBot

        $call = { Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName' }

        $call | Should -Throw -ExpectedMessage '*has no output registryName*'
    }
}

Describe 'Get-ResourceType' {
    It 'gives namespace and type of a top-level resource' {
        $type = Get-ResourceType -Name 'Microsoft.KeyVault/vaults/kv-x'

        $type | Should -Be 'Microsoft.KeyVault/vaults'
    }

    It 'gives the full type of a nested resource' {
        $type = Get-ResourceType -Name 'Microsoft.Storage/storageAccounts/st-x/blobServices/default'

        $type | Should -Be 'Microsoft.Storage/storageAccounts/blobServices'
    }
}

Describe 'Get-WhatIfSummary' {
    BeforeAll {
        $script:group = '/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-x/providers'
        $script:knownNoise = @{ 'Microsoft.App/managedEnvironments' = @('properties.publicNetworkAccess') }
        $script:environment = "$group/Microsoft.App/managedEnvironments/cae-x"
    }

    It 'counts a resource to create as a change' {
        $changes = @([pscustomobject]@{ changeType = 'Create'; resourceId = "$group/Microsoft.KeyVault/vaults/kv-x"; delta = $null })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -Be @('Create Microsoft.KeyVault/vaults/kv-x')
        $summary.Unknown | Should -BeNullOrEmpty
        $summary.Ignored | Should -BeNullOrEmpty
    }

    It 'leaves out a resource without changes' {
        $changes = @([pscustomobject]@{ changeType = 'NoChange'; resourceId = "$group/Microsoft.KeyVault/vaults/kv-x"; delta = $null })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -BeNullOrEmpty
        $summary.Ignored | Should -BeNullOrEmpty
    }

    It 'ignores a deleted property that is on the list of known noise' {
        $delta = [pscustomobject]@{ path = 'properties.publicNetworkAccess'; propertyChangeType = 'Delete'; before = 'Enabled'; after = $null }
        $changes = @([pscustomobject]@{ changeType = 'Modify'; resourceId = $environment; delta = @($delta) })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -BeNullOrEmpty
        $summary.Ignored | Should -Be @('Modify Microsoft.App/managedEnvironments/cae-x properties.publicNetworkAccess: filled in by Azure, not set by the template')
    }

    It 'counts a deleted property that is not on the list as a change' {
        $delta = [pscustomobject]@{ path = 'properties.zoneRedundant'; propertyChangeType = 'Delete'; before = $true; after = $null }
        $changes = @([pscustomobject]@{ changeType = 'Modify'; resourceId = $environment; delta = @($delta) })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -Be @('Modify Microsoft.App/managedEnvironments/cae-x properties.zoneRedundant: true -> null')
        $summary.Ignored | Should -BeNullOrEmpty
    }

    It 'marks a value known only during the deployment as not evaluable' {
        $delta = [pscustomobject]@{ path = 'properties.customerId'; propertyChangeType = 'Modify'; before = 'abc'; after = "[reference('x').customerId]" }
        $changes = @([pscustomobject]@{ changeType = 'Modify'; resourceId = $environment; delta = @($delta) })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -BeNullOrEmpty
        $summary.Unknown | Should -Be @('Modify Microsoft.App/managedEnvironments/cae-x properties.customerId: what-if cannot evaluate this value before the deployment')
    }

    It 'shows a property the template changes, with its old and new value' {
        $delta = [pscustomobject]@{ path = 'properties.retentionInDays'; propertyChangeType = 'Modify'; before = 30; after = 60 }
        $changes = @([pscustomobject]@{ changeType = 'Modify'; resourceId = "$group/Microsoft.OperationalInsights/workspaces/log-x"; delta = @($delta) })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -Be @('Modify Microsoft.OperationalInsights/workspaces/log-x properties.retentionInDays: 30 -> 60')
    }

    It 'marks a role assignment whose name depends on the deployment as not evaluable' {
        $id = "[extensionResourceId('$group/Microsoft.KeyVault/vaults/kv-x', 'Microsoft.Authorization/roleAssignments', guid('x'))]"
        $changes = @([pscustomobject]@{ changeType = 'Unsupported'; resourceId = $id; delta = $null })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -BeNullOrEmpty
        $summary.Unknown | Should -Be @('Role assignment on kv-x: what-if cannot evaluate its name before the deployment')
    }

    It 'shows an unsupported change that is not a role assignment' {
        $changes = @([pscustomobject]@{ changeType = 'Unsupported'; resourceId = "$group/Microsoft.Search/searchServices/srch-x"; delta = $null })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Changes | Should -Be @('Unsupported Microsoft.Search/searchServices/srch-x')
    }

    It 'gives its lines also when the script runs with -WhatIf' {
        $changes = @([pscustomobject]@{ changeType = 'Create'; resourceId = "$group/Microsoft.KeyVault/vaults/kv-x"; delta = $null })
        $global:WhatIfPreference = $true

        try { $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise }
        finally { $global:WhatIfPreference = $false }

        $summary.Changes | Should -Be @('Create Microsoft.KeyVault/vaults/kv-x')
    }

    It 'gives no lines for an empty what-if' {
        $summary = Get-WhatIfSummary -Changes @() -KnownNoise $knownNoise

        $summary.Changes | Should -BeNullOrEmpty
        $summary.Unknown | Should -BeNullOrEmpty
        $summary.Ignored | Should -BeNullOrEmpty
    }
}

Describe 'Format-WhatIfVerdict' {
    It 'counts the changes when there are any' {
        $summary = [pscustomobject]@{ Changes = @('a', 'b'); Unknown = @(); Ignored = @() }

        $verdict = Format-WhatIfVerdict -Template 'foundation.bicep' -Summary $summary

        $verdict | Should -Be 'foundation.bicep: 2 change(s).'
    }

    It 'says no changes when nothing changes and nothing is unknown' {
        $summary = [pscustomobject]@{ Changes = @(); Unknown = @(); Ignored = @() }

        $verdict = Format-WhatIfVerdict -Template 'foundation.bicep' -Summary $summary

        $verdict | Should -Be 'foundation.bicep: no changes.'
    }

    It 'promises only what what-if can see when lines are unknown' {
        $summary = [pscustomobject]@{ Changes = @(); Unknown = @('a', 'b', 'c'); Ignored = @('d') }

        $verdict = Format-WhatIfVerdict -Template 'foundation.bicep' -Summary $summary

        $verdict | Should -Be 'foundation.bicep: no changes that what-if can see; 3 line(s) what-if cannot evaluate, decided by the deployment; 1 known noise line(s) ignored (config/whatif-noise.yaml).'
    }
}
