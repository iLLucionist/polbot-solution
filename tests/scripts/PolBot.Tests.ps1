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

    It 'returns the text as printed and asks for no output format with -Text' {
        Mock az { $global:LASTEXITCODE = 0; "az $($args -join ' ')" } -ModuleName PolBot

        $result = Invoke-Az -Text -Arguments 'deployment', 'group', 'what-if'

        $result | Should -Be 'az deployment group what-if --only-show-errors'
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
