BeforeAll {
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psm1" -Force
}

Describe 'Get-CommandName' {
    It 'keeps the command and drops the options' {
        $name = Get-CommandName -Arguments 'group', 'create', '--name', 'rg-x', '--location', 'westeurope'

        $name | Should -Be 'group create'
    }

    It 'keeps a command without options whole' {
        $name = Get-CommandName -Arguments 'account', 'show'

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

Describe 'Invoke-TeamsCli' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'asks for JSON and returns the output as objects' {
        Mock teams { $global:LASTEXITCODE = 0; '{"teamsAppId": "made-up-app", "botId": "made-up-bot"}' } -ModuleName PolBot

        $result = Invoke-TeamsCli -Arguments 'app', 'create', '--name', 'x'

        $result.botId | Should -Be 'made-up-bot'
        Should -Invoke teams -ModuleName PolBot -ParameterFilter { $args[-1] -eq '--json' }
    }

    It 'names the failed command without its options and repeats what the CLI reported' {
        Mock teams { $global:LASTEXITCODE = 1; '{"ok": false, "error": {"code": "AUTH_REQUIRED", "message": "Not logged in."}}' } -ModuleName PolBot

        $call = { Invoke-TeamsCli -Arguments 'app', 'create', '--name', 'x' }

        $call | Should -Throw -ExpectedMessage 'teams app create failed with exit code 1: *Not logged in.*'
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

Describe 'Copy-VaultSecret' {
    BeforeAll {
        # az as two vaults: the source holds a made-up value, the target what the test puts in $targetValue.
        $script:fakeVaults = {
            $global:LASTEXITCODE = 0
            $vault = $args[[array]::IndexOf($args, '--vault-name') + 1]
            $id = '"https://kv-new.vault.azure.net/secrets/bot-client-secret/1"'
            if ($args[2] -eq 'list') { return $script:targetValue ? "[$id]" : '[]' }
            if ($args[2] -eq 'set') { return $id }
            if ($vault -eq 'kv-old') { return '"made-up-value"' }
            return "{""id"": $id, ""value"": ""$($script:targetValue)""}"
        }
        $script:copy = @{ Subscription = '00000000-0000-0000-0000-000000000001'; SourceVault = 'kv-old'; TargetVault = 'kv-new'; Name = 'bot-client-secret' }
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'stores the value of the source in an empty target and returns only the ID' {
        $script:targetValue = ''
        Mock az $fakeVaults -ModuleName PolBot

        $result = Copy-VaultSecret @copy

        $result | Should -Be 'https://kv-new.vault.azure.net/secrets/bot-client-secret/1'
        Should -Invoke az -ModuleName PolBot -Times 1 -ParameterFilter {
            $args[2] -eq 'set' -and $args -contains 'kv-new' -and $args -contains '--value=made-up-value'
        }
    }

    It 'stores nothing when the target already holds the same value' {
        $script:targetValue = 'made-up-value'
        Mock az $fakeVaults -ModuleName PolBot

        $result = Copy-VaultSecret @copy

        $result | Should -Be 'https://kv-new.vault.azure.net/secrets/bot-client-secret/1'
        Should -Invoke az -ModuleName PolBot -Times 0 -ParameterFilter { $args[2] -eq 'set' }
    }

    It 'stores a new version when the target holds another value' {
        $script:targetValue = 'older-made-up-value'
        Mock az $fakeVaults -ModuleName PolBot

        $null = Copy-VaultSecret @copy

        Should -Invoke az -ModuleName PolBot -Times 1 -ParameterFilter { $args[2] -eq 'set' -and $args -contains '--value=made-up-value' }
    }

    It 'never puts the value in its output' {
        $script:targetValue = ''
        Mock az $fakeVaults -ModuleName PolBot

        $output = Copy-VaultSecret @copy *>&1 | Out-String

        $output | Should -Not -Match 'made-up-value'
    }

    It 'names the command and not the value when az fails' {
        Mock az { $global:LASTEXITCODE = ($args[2] -eq 'set') ? 1 : 0; ($args[2] -eq 'list') ? '[]' : '"made-up-value"' } -ModuleName PolBot

        $call = { Copy-VaultSecret @copy }

        $call | Should -Throw -ExpectedMessage 'az keyvault secret set failed with exit code 1.'
    }
}

Describe 'Get-EnvFileValue' {
    It 'returns the value of the key' {
        $lines = 'CLIENT_ID=made-up-id', 'CLIENT_SECRET=made~up.Value_1', 'TENANT_ID=made-up-tenant'

        $value = Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET'

        $value | Should -Be 'made~up.Value_1'
    }

    It 'leaves out quotes around the value' {
        $lines = @('CLIENT_SECRET="-made~up.Value_2"')

        $value = Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET'

        $value | Should -Be '-made~up.Value_2'
    }

    It 'fails when the key is missing' {
        $lines = @('CLIENT_ID=made-up-id')

        $call = { Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET' }

        $call | Should -Throw -ExpectedMessage 'Expected one line CLIENT_SECRET= in the file, found 0.'
    }

    It 'fails when the key is there twice, without showing a value' {
        $lines = 'CLIENT_SECRET=made-up-one', 'CLIENT_SECRET=made-up-two'

        $call = { Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET' }

        $call | Should -Throw -ExpectedMessage 'Expected one line CLIENT_SECRET= in the file, found 2.'
    }

    It 'fails when the value is empty' {
        $lines = @('CLIENT_SECRET=')

        $call = { Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET' }

        $call | Should -Throw -ExpectedMessage 'CLIENT_SECRET is empty in the file.'
    }
}

Describe 'Get-TeamsAppUpdateArgumentList' {
    BeforeAll {
        $script:appConfig = @{
            developer        = 'Made-up Developer'
            shortDescription = 'Een verzonnen korte omschrijving'
            longDescription  = 'Een verzonnen lange omschrijving.'
            accentColor      = '#4464EE'
            version          = '1.1.0'
        }
    }

    It 'sets scope, details and version, each as one --option=value argument' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig

        $arguments | Should -Be @(
            'app', 'update', 'made-up-app', '--scopes=personal',
            '--developer=Made-up Developer',
            '--short-description=Een verzonnen korte omschrijving',
            '--long-description=Een verzonnen lange omschrijving.',
            '--version=1.1.0'
        )
    }

    It 'passes both icons when both paths are given' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig -ColorIconPath '/x/color.png' -OutlineIconPath '/x/outline.png'

        $arguments[-2..-1] | Should -Be @('--color-icon=/x/color.png', '--outline-icon=/x/outline.png')
    }

    It 'passes only the icon whose path is given' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig -OutlineIconPath '/x/outline.png'

        $arguments | Should -Contain '--outline-icon=/x/outline.png'
        $arguments | Where-Object { $_ -like '--color-icon*' } | Should -BeNullOrEmpty
    }

    It 'passes no icon when no path is given' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig -ColorIconPath '' -OutlineIconPath ''

        $arguments | Where-Object { $_ -like '--*icon*' } | Should -BeNullOrEmpty
    }

    It 'keeps a value that starts with a dash inside its argument' {
        $config = $appConfig.Clone()
        $config['developer'] = '-dash'

        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $config

        $arguments | Should -Contain '--developer=-dash'
    }

    It 'accepts a short description of exactly 80 characters' {
        $config = $appConfig.Clone()
        $config['shortDescription'] = 'a' * 80

        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $config

        $arguments | Should -Contain "--short-description=$('a' * 80)"
    }

    It 'refuses a short description of more than 80 characters' {
        $config = $appConfig.Clone()
        $config['shortDescription'] = 'a' * 81

        $call = { Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $config }

        $call | Should -Throw -ExpectedMessage '*81 characters; at most 80*'
    }
}

Describe 'Get-AccentColorArgumentList' {
    It 'sets the colour as JSON text, with --yes' {
        $arguments = Get-AccentColorArgumentList -TeamsAppId 'made-up-app' -AccentColor '#4464ee'

        $arguments | Should -Be @('app', 'manifest', 'update', 'made-up-app', '--set-json=accentColor="#4464ee"', '--yes')
    }

    It 'refuses <Color>' -ForEach @(
        @{ Color = '4464EE' }
        @{ Color = '#4464E' }
        @{ Color = '#4464EEF' }
        @{ Color = '#4464EG' }
        @{ Color = 'blue' }
        @{ Color = '' }
    ) {
        $call = { Get-AccentColorArgumentList -TeamsAppId 'made-up-app' -AccentColor $Color }

        $call | Should -Throw -ExpectedMessage '*expected # and six hexadecimal digits*'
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
