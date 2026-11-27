BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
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

Describe 'Expand-WhatIfDelta' {
    It 'returns a change without changes inside as it is' {
        $delta = [pscustomobject]@{ path = 'properties.retentionInDays'; propertyChangeType = 'Modify'; before = 30; after = 60; children = $null }

        $leaves = @(Expand-WhatIfDelta -Delta $delta)

        $leaves | Should -HaveCount 1
        $leaves[0].path | Should -Be 'properties.retentionInDays'
    }

    It 'gives a change inside an array item its full path, with the index' {
        $image = [pscustomobject]@{ path = 'image'; propertyChangeType = 'Modify'; before = 'a:1'; after = 'a:2'; children = $null }
        $item = [pscustomobject]@{ path = '0'; propertyChangeType = 'Modify'; before = $null; after = $null; children = @($image) }
        $delta = [pscustomobject]@{ path = 'properties.template.containers'; propertyChangeType = 'Array'; before = $null; after = $null; children = @($item) }

        $leaves = @(Expand-WhatIfDelta -Delta $delta)

        $leaves | Should -HaveCount 1
        $leaves[0].path | Should -Be 'properties.template.containers[0].image'
        $leaves[0].before | Should -Be 'a:1'
        $leaves[0].after | Should -Be 'a:2'
    }

    It 'returns an item added to an array as one change' {
        $item = [pscustomobject]@{ path = '1'; propertyChangeType = 'Create'; before = $null; after = [pscustomobject]@{ name = 'x' }; children = $null }
        $delta = [pscustomobject]@{ path = 'properties.configuration.secrets'; propertyChangeType = 'Array'; before = $null; after = $null; children = @($item) }

        $leaves = @(Expand-WhatIfDelta -Delta $delta)

        $leaves | Should -HaveCount 1
        $leaves[0].path | Should -Be 'properties.configuration.secrets[1]'
        $leaves[0].propertyChangeType | Should -Be 'Create'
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

    It 'reads the changes inside an array one by one' {
        $image = [pscustomobject]@{ path = 'image'; propertyChangeType = 'Modify'; before = 'cr.azurecr.io/a:1'; after = "[format('{0}/a:1', reference('x').loginServer)]"; children = $null }
        $env = [pscustomobject]@{ path = 'env'; propertyChangeType = 'Create'; before = $null; after = @([pscustomobject]@{ name = 'CLIENT_ID'; value = 'abc' }); children = $null }
        $item = [pscustomobject]@{ path = '0'; propertyChangeType = 'Modify'; before = $null; after = $null; children = @($image, $env) }
        $delta = [pscustomobject]@{ path = 'properties.template.containers'; propertyChangeType = 'Array'; before = $null; after = $null; children = @($item) }
        $changes = @([pscustomobject]@{ changeType = 'Modify'; resourceId = "$group/Microsoft.App/containerApps/ca-x"; delta = @($delta) })

        $summary = Get-WhatIfSummary -Changes $changes -KnownNoise $knownNoise

        $summary.Unknown | Should -Be @('Modify Microsoft.App/containerApps/ca-x properties.template.containers[0].image: what-if cannot evaluate this value before the deployment')
        $summary.Changes | Should -Be @('Modify Microsoft.App/containerApps/ca-x properties.template.containers[0].env: null -> [{"name":"CLIENT_ID","value":"abc"}]')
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

Describe 'Format-WhatIfReport' {
    It 'lists changes, then unknown, then ignored lines, and ends with the verdict' {
        $summary = [pscustomobject]@{ Changes = @('c1'); Unknown = @('u1'); Ignored = @('i1') }

        $lines = @(Format-WhatIfReport -Template 'app.bicep' -Summary $summary)

        $lines | Should -Be @(
            '  change   c1'
            '  unknown  u1'
            '  ignored  i1'
            'app.bicep: 1 change(s); 1 line(s) what-if cannot evaluate, decided by the deployment; 1 known noise line(s) ignored (config/whatif-noise.yaml).'
        )
    }

    It 'gives only the verdict for an empty what-if' {
        $summary = [pscustomobject]@{ Changes = @(); Unknown = @(); Ignored = @() }

        $lines = @(Format-WhatIfReport -Template 'app.bicep' -Summary $summary)

        $lines | Should -Be @('app.bicep: no changes.')
    }
}

Describe 'Invoke-WhatIf' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'asks az for the what-if as data and returns its lines with the verdict' {
        $json = '{"changes": [{"changeType": "Create", "resourceId": "/subscriptions/s/resourceGroups/rg-x/providers/Microsoft.KeyVault/vaults/kv-x"}]}'
        Mock az { $global:LASTEXITCODE = 0; $json } -ModuleName Cli

        $lines = @(Invoke-WhatIf -Arguments '--resource-group', 'rg-x' -Template 'foundation.bicep' -KnownNoise @{})

        $lines | Should -Be @('  change   Create Microsoft.KeyVault/vaults/kv-x', 'foundation.bicep: 1 change(s).')
        Should -Invoke az -ModuleName Cli -ParameterFilter { ($args[0..3] -join ' ') -eq 'deployment group what-if --no-pretty-print' }
    }
}
