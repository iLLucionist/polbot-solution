BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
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
        Mock az { $global:LASTEXITCODE = 0; ($args[1] -eq 'exists') ? 'false' : '{}' } -ModuleName Cli

        $created = Initialize-ResourceGroup -Config $config

        $created | Should -BeTrue
        Should -Invoke az -ModuleName Cli -Times 1 -ParameterFilter { $args[1] -eq 'create' -and $args -contains 'northeurope' }
    }

    It 'leaves an existing group alone' {
        Mock az { $global:LASTEXITCODE = 0; ($args[1] -eq 'exists') ? 'true' : '{}' } -ModuleName Cli

        $created = Initialize-ResourceGroup -Config $config

        $created | Should -BeFalse
        Should -Invoke az -ModuleName Cli -Times 0 -ParameterFilter { $args[1] -eq 'create' }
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
        Mock az { $global:LASTEXITCODE = 0; '{"registryName": {"type": "String", "value": "crpolbotpocneu01abc123"}}' } -ModuleName Cli

        $value = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName'

        $value | Should -Be 'crpolbotpocneu01abc123'
        Should -Invoke az -ModuleName Cli -Times 1 -ParameterFilter { $args -contains 'foundation' -and $args -contains 'rg-polbot-poc-neu-01' }
    }

    It 'tells to deploy again when the output is missing' {
        Mock az { $global:LASTEXITCODE = 0; '{"other": {"type": "String", "value": "x"}}' } -ModuleName Cli

        $call = { Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName' }

        $call | Should -Throw -ExpectedMessage 'Deployment foundation has no output registryName; deploy it again first.'
    }

    It 'tells to deploy again when the deployment has no outputs' {
        Mock az { $global:LASTEXITCODE = 0 } -ModuleName Cli

        $call = { Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'registryName' }

        $call | Should -Throw -ExpectedMessage '*has no output registryName*'
    }
}
