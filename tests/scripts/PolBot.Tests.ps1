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

    It 'names the failed command without its option values' {
        Mock az { $global:LASTEXITCODE = 3 } -ModuleName PolBot

        $call = { Invoke-Az -Arguments 'keyvault', 'secret', 'set', '--value', 'not-a-real-secret' }

        $call | Should -Throw -ExpectedMessage 'az keyvault secret set failed with exit code 3.'
    }
}

Describe 'Get-EnvironmentConfig' {
    It 'tells to run init-environment when the file is missing' {
        $call = { Get-EnvironmentConfig -Environment 'no-such-environment' }

        $call | Should -Throw -ExpectedMessage '*run scripts/init-environment.ps1 first*'
    }
}
