BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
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
        Mock az { $global:LASTEXITCODE = 0; '{"location": "westeurope"}' } -ModuleName Cli

        $result = Invoke-Az -Arguments 'group', 'show', '--name', 'rg-x'

        $result.location | Should -Be 'westeurope'
    }

    It 'returns nothing for a command that prints nothing' {
        Mock az { $global:LASTEXITCODE = 0 } -ModuleName Cli

        $result = Invoke-Az -Arguments 'group', 'delete', '--name', 'rg-x', '--yes'

        $result | Should -BeNullOrEmpty
    }

    It 'names the failed command without its option values' {
        Mock az { $global:LASTEXITCODE = 3 } -ModuleName Cli

        $call = { Invoke-Az -Arguments 'keyvault', 'secret', 'set', '--value', 'not-a-real-secret' }

        $call | Should -Throw -ExpectedMessage 'az keyvault secret set failed with exit code 3.'
    }
}

Describe 'Invoke-TeamsCli' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'asks for JSON and returns the output as objects' {
        Mock teams { $global:LASTEXITCODE = 0; '{"teamsAppId": "made-up-app", "botId": "made-up-bot"}' } -ModuleName Cli

        $result = Invoke-TeamsCli -Arguments 'app', 'create', '--name', 'x'

        $result.botId | Should -Be 'made-up-bot'
        Should -Invoke teams -ModuleName Cli -ParameterFilter { $args[-1] -eq '--json' }
    }

    It 'names the failed command without its options and repeats what the CLI reported' {
        Mock teams { $global:LASTEXITCODE = 1; '{"ok": false, "error": {"code": "AUTH_REQUIRED", "message": "Not logged in."}}' } -ModuleName Cli

        $call = { Invoke-TeamsCli -Arguments 'app', 'create', '--name', 'x' }

        $call | Should -Throw -ExpectedMessage 'teams app create failed with exit code 1: *Not logged in.*'
    }
}
