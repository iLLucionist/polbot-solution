BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"

    # A small but complete naming file, as ConvertFrom-Yaml -Ordered gives it.
    function Get-NamingFixture {
        [ordered]@{
            workload        = 'polbot'
            separator       = '-'
            instance        = '01'
            resourceTypes   = [ordered]@{
                resourceGroup = [ordered]@{ abbreviation = 'rg'; separated = $true; uniqueSuffix = $false }
                keyVault      = [ordered]@{ abbreviation = 'kv'; separated = $true; uniqueSuffix = $false }
            }
            environments    = [ordered]@{ sandbox = 'poc' }
            regions         = [ordered]@{ northeurope = 'neu'; swedencentral = 'swc' }
            regionProposals = [ordered]@{ primaryRegion = 'northeurope'; aiRegion = 'swedencentral'; searchRegion = 'swedencentral' }
        }
    }

    # A complete environment file with made-up values.
    function Get-EnvironmentFixture {
        [ordered]@{
            tenantId             = '00000000-0000-0000-0000-000000000001'
            subscriptionId       = '00000000-0000-0000-0000-000000000002'
            resourceGroup        = 'rg-polbot-poc-neu-01'
            builderObjectId      = '00000000-0000-0000-0000-000000000003'
            primaryRegion        = 'northeurope'
            aiRegion             = 'swedencentral'
            searchRegion         = 'swedencentral'
            searchSku            = 'basic'
            botClientId          = ''
            teamsAppId           = ''
            allowedUserObjectIds = @()
            searchIndexName      = 'polbot-corpus'
            minReplicas          = 1
            maxReplicas          = 1
            cpu                  = '0.25'
            memory               = '0.5Gi'
            appLogRetentionDays  = 30
            corpusPath           = '../polbot-source-corpus'
        }
    }
}

Describe 'Get-NamingConfigError' {
    It 'finds nothing wrong in the naming file of the repository' {
        $naming = Get-ConfigFile -Path 'naming.yaml'

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -BeNullOrEmpty
    }

    It 'names a map that is missing and checks nothing further' {
        $naming = Get-NamingFixture
        $naming.Remove('regionProposals')

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @('regionProposals is missing')
    }

    It 'names a type without an abbreviation' {
        $naming = Get-NamingFixture
        $naming.resourceTypes.keyVault.Remove('abbreviation')

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @('resourceTypes.keyVault.abbreviation is missing or empty')
    }

    It 'names a form value that is not true or false' {
        $naming = Get-NamingFixture
        $naming.resourceTypes.keyVault.separated = 'yes'

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @('resourceTypes.keyVault.separated is not true or false')
    }

    It 'names a type that has no form at all' {
        $naming = Get-NamingFixture
        $naming.resourceTypes.keyVault = 'kv'

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @('resourceTypes.keyVault has no abbreviation, separated and uniqueSuffix')
    }

    It 'refuses a suffix on the resource group' {
        $naming = Get-NamingFixture
        $naming.resourceTypes.resourceGroup.uniqueSuffix = $true

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @('resourceTypes.resourceGroup.uniqueSuffix is true; a resource group cannot have a suffix')
    }

    It 'names a missing resource group type' {
        $naming = Get-NamingFixture
        $naming.resourceTypes.Remove('resourceGroup')

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @('resourceTypes.resourceGroup is missing')
    }

    It 'names a region proposal that is not a key of regions' {
        $naming = Get-NamingFixture
        $naming.regionProposals.aiRegion = 'westeurope'

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @("regionProposals.aiRegion 'westeurope' is not a key of regions")
    }

    It 'names a region proposal that is missing' {
        $naming = Get-NamingFixture
        $naming.regionProposals.Remove('searchRegion')

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems | Should -Be @("regionProposals.searchRegion '' is not a key of regions")
    }

    It 'names every problem at once' {
        $naming = Get-NamingFixture
        $naming.resourceTypes.keyVault.uniqueSuffix = 'no'
        $naming.regionProposals.primaryRegion = 'westeurope'

        $problems = @(Get-NamingConfigError -Naming $naming)

        $problems.Count | Should -Be 2
    }
}

Describe 'Get-EnvironmentConfigError' {
    BeforeDiscovery {
        # Every key of the environment file that foundation.bicep or app.bicep reads as config.<key>.
        $entries = 'foundation.bicep', 'app.bicep' | ForEach-Object { Join-Path $PSScriptRoot "../../infra/$_" }
        $bicepKeys = Select-String -Path $entries -Pattern '\bconfig\.(\w+)' -AllMatches |
            ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
    }

    # The real environment file is local and not in Git (design §12.4); the example is, and must keep up.
    It 'finds nothing wrong in the example file of the repository' {
        $config = Get-ConfigFile -Path 'environments/example.yaml'
        $naming = Get-ConfigFile -Path 'naming.yaml'

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming $naming -Environment 'sandbox')

        $problems | Should -BeNullOrEmpty
    }

    It 'names an environment without a code' {
        $problems = @(Get-EnvironmentConfigError -Config (Get-EnvironmentFixture) -Naming (Get-NamingFixture) -Environment 'staging')

        $problems | Should -Be @("environment 'staging' has no code under environments in config/naming.yaml")
    }

    It 'names a key that needs a value and is missing' {
        $config = Get-EnvironmentFixture
        $config.Remove('searchIndexName')

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('searchIndexName is missing or empty')
    }

    It 'names a key that needs a value and is empty' {
        $config = Get-EnvironmentFixture
        $config.tenantId = ''

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('tenantId is missing or empty')
    }

    It 'takes 0 as a value' {
        $config = Get-EnvironmentFixture
        $config.minReplicas = 0

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -BeNullOrEmpty
    }

    It 'takes an empty botClientId, teamsAppId and allowlist' {
        $problems = @(Get-EnvironmentConfigError -Config (Get-EnvironmentFixture) -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -BeNullOrEmpty
    }

    It 'names a key that may be empty but is missing' {
        $config = Get-EnvironmentFixture
        $config.Remove('teamsAppId')

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('teamsAppId is missing')
    }

    It 'refuses an allowlist key without a value' {
        $config = Get-EnvironmentFixture
        $config.allowedUserObjectIds = $null

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('allowedUserObjectIds is not a list')
    }

    It 'refuses an allowlist written as one text' {
        $config = Get-EnvironmentFixture
        $config.allowedUserObjectIds = '00000000-0000-0000-0000-000000000003'

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('allowedUserObjectIds is not a list')
    }

    It 'names a missing corpusPath, which publish-sources.ps1 and build-corpus.ps1 read' {
        $config = Get-EnvironmentFixture
        $config.Remove('corpusPath')

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('corpusPath is missing or empty')
    }

    It 'names a missing searchSku' {
        $config = Get-EnvironmentFixture
        $config.Remove('searchSku')

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @('searchSku is missing or empty')
    }

    # Bicep reports no missing key since environments[environment] (N-17): this check is the one early catch.
    It 'names a missing <_>, which a Bicep entry reads' -ForEach $bicepKeys {
        $config = Get-EnvironmentFixture
        $config.Remove($_)

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems -like "$_ *" | Should -Not -BeNullOrEmpty
    }

    It 'names a region without a code' {
        $config = Get-EnvironmentFixture
        $config.searchRegion = 'westeurope'

        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-NamingFixture) -Environment 'sandbox')

        $problems | Should -Be @("searchRegion 'westeurope' has no code under regions in config/naming.yaml")
    }
}

Describe 'Get-ApplicationConfigError' {
    BeforeDiscovery {
        # Every key of application.yaml that a Bicep entry reads as application.<key>; not the file name itself.
        $entries = 'foundation.bicep', 'app.bicep' | ForEach-Object { Join-Path $PSScriptRoot "../../infra/$_" }
        $applicationKeys = Select-String -Path $entries -Pattern '\bapplication\.(?!yaml\b)(\w+)' -AllMatches |
            ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
    }

    It 'finds nothing wrong in the application file of the repository' {
        $config = Get-ConfigFile -Path 'application.yaml'

        $problems = @(Get-ApplicationConfigError -Config $config)

        $problems | Should -BeNullOrEmpty
    }

    It 'names a capacity without a value' {
        $config = Get-ConfigFile -Path 'application.yaml'
        $config.chatCapacity = $null

        $problems = @(Get-ApplicationConfigError -Config $config)

        $problems | Should -Be @('chatCapacity is missing or empty')
    }

    It 'names a missing <_>, which a Bicep entry reads' -ForEach $applicationKeys {
        $config = Get-ConfigFile -Path 'application.yaml'
        $config.Remove($_)

        $problems = @(Get-ApplicationConfigError -Config $config)

        $problems | Should -Be @("$_ is missing or empty")
    }
}

Describe 'Get-ConfigFile' {
    It 'names the file that is missing' {
        $call = { Get-ConfigFile -Path 'no-such-file.yaml' }

        $call | Should -Throw -ExpectedMessage 'config/no-such-file.yaml not found.'
    }
}

Describe 'Get-EnvironmentConfig' {
    It 'tells to run init-environment when the file is missing' {
        $call = { Get-EnvironmentConfig -Environment 'no-such-environment' }

        $call | Should -Throw -ExpectedMessage '*run scripts/init-environment.ps1 first*'
    }
}
