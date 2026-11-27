BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"

    $script:naming = @{
        workload      = 'polbot'
        separator     = '-'
        instance      = '01'
        resourceTypes = @{ resourceGroup = @{ abbreviation = 'rg'; separated = $true; uniqueSuffix = $false } }
        environments  = @{ sandbox = 'poc' }
        regions       = @{ westeurope = 'weu' }
    }

    $script:values = [ordered]@{
        tenantId    = '00000000-0000-0000-0000-000000000001'
        region      = 'westeurope'
        alertEmails = @('builder@example.com')
        botClientId = ''
    }
}

Describe 'Get-ResourceGroupName' {
    It 'joins type, workload, environment, region and instance' {
        $name = Get-ResourceGroupName -Naming $naming -Environment 'sandbox' -Region 'westeurope'

        $name | Should -Be 'rg-polbot-poc-weu-01'
    }

    It 'gives the design example from config/naming.yaml' {
        $realNaming = Get-Content "$PSScriptRoot/../../config/naming.yaml" -Raw | ConvertFrom-Yaml

        $name = Get-ResourceGroupName -Naming $realNaming -Environment 'sandbox' -Region 'northeurope'

        $name | Should -Be 'rg-polbot-poc-neu-01'
    }

    It 'writes the name as one word when the type is not separated' {
        $compact = $naming.Clone()
        $compact.resourceTypes = @{ resourceGroup = @{ abbreviation = 'rg'; separated = $false; uniqueSuffix = $false } }

        $name = Get-ResourceGroupName -Naming $compact -Environment 'sandbox' -Region 'westeurope'

        $name | Should -Be 'rgpolbotpocweu01'
    }

    It 'refuses a suffix on the resource group' {
        $suffixed = $naming.Clone()
        $suffixed.resourceTypes = @{ resourceGroup = @{ abbreviation = 'rg'; separated = $true; uniqueSuffix = $true } }

        { Get-ResourceGroupName -Naming $suffixed -Environment 'sandbox' -Region 'westeurope' } |
            Should -Throw '*cannot have a suffix*'
    }

    It 'refuses a region without a code' {
        { Get-ResourceGroupName -Naming $naming -Environment 'sandbox' -Region 'northeurope' } |
            Should -Throw "*Region 'northeurope'*"
    }

    It 'refuses an environment without a code' {
        { Get-ResourceGroupName -Naming $naming -Environment 'staging' -Region 'westeurope' } |
            Should -Throw "*Environment 'staging'*"
    }
}

Describe 'Get-RegionConfig' {
    BeforeAll {
        $script:regionNaming = $naming.Clone()
        $regionNaming.regions = @{ westeurope = 'weu'; northeurope = 'neu' }
        $script:current = [ordered]@{ aiRegion = 'swedencentral'; searchRegion = 'swedencentral' }
    }

    It 'names the group after the new primary region' {
        $config = Get-RegionConfig -Naming $regionNaming -Environment 'sandbox' -Current $current -PrimaryRegion 'northeurope'

        $config.primaryRegion | Should -Be 'northeurope'
        $config.resourceGroup | Should -Be 'rg-polbot-poc-neu-01'
    }

    It 'keeps the AI and Search regions when none are given' {
        $config = Get-RegionConfig -Naming $regionNaming -Environment 'sandbox' -Current $current -PrimaryRegion 'northeurope'

        $config.aiRegion | Should -Be 'swedencentral'
        $config.searchRegion | Should -Be 'swedencentral'
    }

    It 'takes new AI and Search regions when given' {
        $config = Get-RegionConfig -Naming $regionNaming -Environment 'sandbox' -Current $current -PrimaryRegion 'northeurope' -AiRegion 'westeurope' -SearchRegion 'northeurope'

        $config.aiRegion | Should -Be 'westeurope'
        $config.searchRegion | Should -Be 'northeurope'
    }

    It 'refuses a primary region without a code' {
        $call = { Get-RegionConfig -Naming $regionNaming -Environment 'sandbox' -Current $current -PrimaryRegion 'francecentral' }

        $call | Should -Throw "*Region 'francecentral'*"
    }
}

Describe 'ConvertTo-EnvironmentYaml' {
    It 'writes every value of a new file, empty ones as empty strings' {
        $config = ConvertTo-EnvironmentYaml -Current @{} -Values $values | ConvertFrom-Yaml -Ordered

        $config.tenantId | Should -Be '00000000-0000-0000-0000-000000000001'
        $config.botClientId | Should -BeExactly ''
        @($config.alertEmails) | Should -Be @('builder@example.com')
    }

    It 'keeps the order of the values in a new file' {
        $config = ConvertTo-EnvironmentYaml -Current @{} -Values $values | ConvertFrom-Yaml -Ordered

        @($config.Keys) | Should -Be @('tenantId', 'region', 'alertEmails', 'botClientId')
    }

    It 'keeps a filled value without -Force' {
        $current = [ordered]@{ region = 'swedencentral' }

        $config = ConvertTo-EnvironmentYaml -Current $current -Values $values | ConvertFrom-Yaml -Ordered

        $config.region | Should -Be 'swedencentral'
    }

    It 'fills an empty value without -Force' {
        $current = [ordered]@{ region = '' }

        $config = ConvertTo-EnvironmentYaml -Current $current -Values $values | ConvertFrom-Yaml -Ordered

        $config.region | Should -Be 'westeurope'
    }

    It 'replaces a filled value with -Force' {
        $current = [ordered]@{ region = 'swedencentral' }

        $config = ConvertTo-EnvironmentYaml -Current $current -Values $values -Force | ConvertFrom-Yaml -Ordered

        $config.region | Should -Be 'westeurope'
    }

    It 'never erases a filled value with an empty one, also with -Force' {
        $current = [ordered]@{ botClientId = '00000000-0000-0000-0000-000000000002' }

        $config = ConvertTo-EnvironmentYaml -Current $current -Values $values -Force | ConvertFrom-Yaml -Ordered

        $config.botClientId | Should -Be '00000000-0000-0000-0000-000000000002'
    }

    It 'keeps keys the script does not know, also with -Force' {
        $current = [ordered]@{ searchSku = 'basic' }

        $config = ConvertTo-EnvironmentYaml -Current $current -Values $values -Force | ConvertFrom-Yaml -Ordered

        $config.searchSku | Should -Be 'basic'
    }

    It 'gives the same content on a second run' {
        $first = ConvertTo-EnvironmentYaml -Current @{} -Values $values

        $second = ConvertTo-EnvironmentYaml -Current ($first | ConvertFrom-Yaml -Ordered) -Values $values

        $second | Should -BeExactly $first
    }

    It 'keeps 0 and an empty list without -Force' {
        $current = [ordered]@{ minReplicas = 0; allowedUserObjectIds = @() }
        $new = [ordered]@{ minReplicas = 1; allowedUserObjectIds = @('00000000-0000-0000-0000-000000000003') }

        $config = ConvertTo-EnvironmentYaml -Current $current -Values $new | ConvertFrom-Yaml -Ordered

        $config.minReplicas | Should -Be 0
        @($config.allowedUserObjectIds).Count | Should -Be 0
    }
}

Describe 'Get-EnvironmentStartValue' {
    It 'puts only the builder in the allowlist' {
        $start = Get-EnvironmentStartValue -BuilderObjectId '00000000-0000-0000-0000-000000000003'

        @($start.allowedUserObjectIds) | Should -Be @('00000000-0000-0000-0000-000000000003')
    }

    It 'makes a new environment file that passes the check of the environment configuration' {
        $new = [ordered]@{
            tenantId        = '00000000-0000-0000-0000-000000000001'
            subscriptionId  = '00000000-0000-0000-0000-000000000002'
            resourceGroup   = 'rg-polbot-poc-neu-01'
            builderObjectId = '00000000-0000-0000-0000-000000000003'
            primaryRegion   = 'northeurope'
            aiRegion        = 'swedencentral'
            searchRegion    = 'swedencentral'
            corpusPath      = '../polbot-source-corpus'
            botClientId     = ''
            teamsAppId      = ''
        }
        $start = Get-EnvironmentStartValue -BuilderObjectId $new.builderObjectId
        foreach ($key in $start.Keys) { $new[$key] = $start[$key] }

        $config = ConvertTo-EnvironmentYaml -Current @{} -Values $new | ConvertFrom-Yaml -Ordered
        $problems = @(Get-EnvironmentConfigError -Config $config -Naming (Get-ConfigFile -Path 'naming.yaml') -Environment 'sandbox')

        $problems | Should -BeNullOrEmpty
    }
}

Describe 'Read-Choice' {
    BeforeEach {
        Mock Read-Host { '' } -ModuleName EnvironmentFile
    }

    It 'takes the parameter without asking' {
        $value = Read-Choice -Question 'Region' -Proposal 'westeurope' -Given 'swedencentral' -Current 'northeurope'

        $value | Should -Be 'swedencentral'
        Should -Invoke Read-Host -ModuleName EnvironmentFile -Times 0
    }

    It 'keeps the current value without asking' {
        $value = Read-Choice -Question 'Region' -Proposal 'westeurope' -Current 'northeurope'

        $value | Should -Be 'northeurope'
        Should -Invoke Read-Host -ModuleName EnvironmentFile -Times 0
    }

    It 'asks with -Force and takes the proposal on an empty answer' {
        $value = Read-Choice -Question 'Region' -Proposal 'westeurope' -Current 'northeurope' -Force

        $value | Should -Be 'westeurope'
        Should -Invoke Read-Host -ModuleName EnvironmentFile -Times 1
    }

    It 'takes the answer when one is given' {
        Mock Read-Host { 'swedencentral' } -ModuleName EnvironmentFile

        $value = Read-Choice -Question 'Region' -Proposal 'westeurope'

        $value | Should -Be 'swedencentral'
    }
}
