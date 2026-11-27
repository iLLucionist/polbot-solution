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

        $call | Should -Throw -ExpectedMessage 'az keyvault secret set failed with exit code 3 after 1 attempt(s).'
    }

    It 'tries again after a failure and returns the output of the attempt that works' {
        $script:calls = 0
        Mock az { $script:calls++; $global:LASTEXITCODE = ($script:calls -lt 3) ? 1 : 0; '{"id": "made-up-id"}' } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName Cli

        $result = Invoke-Az -Arguments 'keyvault', 'secret', 'list' -Attempts 5 -DelaySeconds 60

        $result.id | Should -Be 'made-up-id'
        Should -Invoke az -ModuleName Cli -Times 3 -Exactly
        Should -Invoke Start-Sleep -ModuleName Cli -Times 2 -Exactly -ParameterFilter { $Seconds -eq 60 }
    }

    It 'stops after the last attempt, without waiting after it, and names the number of attempts' {
        Mock az { $global:LASTEXITCODE = 1 } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName Cli

        $call = { Invoke-Az -Arguments 'deployment', 'group', 'create' -Attempts 2 -DelaySeconds 60 }

        $call | Should -Throw -ExpectedMessage 'az deployment group create failed with exit code 1 after 2 attempt(s).'
        Should -Invoke az -ModuleName Cli -Times 2 -Exactly
        Should -Invoke Start-Sleep -ModuleName Cli -Times 1 -Exactly
    }

    It 'tries once and does not wait by default' {
        Mock az { $global:LASTEXITCODE = 1 } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName Cli

        $call = { Invoke-Az -Arguments 'group', 'show' }

        $call | Should -Throw
        Should -Invoke az -ModuleName Cli -Times 1 -Exactly
        Should -Invoke Start-Sleep -ModuleName Cli -Times 0 -Exactly
    }
}

Describe 'Invoke-Git' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'runs git in the given tree and returns its output lines' {
        Mock git { $global:LASTEXITCODE = 0; ' M a.txt'; '?? b.txt' } -ModuleName Cli

        $lines = @(Invoke-Git -Path '/repo' -Arguments 'status', '--porcelain')

        $lines | Should -Be @(' M a.txt', '?? b.txt')
        Should -Invoke git -ModuleName Cli -ParameterFilter { ($args[0..2] -join ' ') -eq '-C /repo status' }
    }

    It 'names the failed command without its options' {
        Mock git { $global:LASTEXITCODE = 128 } -ModuleName Cli

        $call = { Invoke-Git -Path '/not-a-repo' -Arguments 'rev-parse', 'HEAD' }

        $call | Should -Throw -ExpectedMessage 'git rev-parse HEAD failed with exit code 128.'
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

Describe 'Invoke-Uv' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'runs the command from the project folder and lets its output through' {
        Mock uv { $global:LASTEXITCODE = 0; 'validate: 3 documents valid' } -ModuleName Cli

        $output = Invoke-Uv -Path '/repo' -Arguments 'polbot-corpus', 'validate', '--source', '/corpus/documents'

        $output | Should -Be 'validate: 3 documents valid'
        Should -Invoke uv -ModuleName Cli -ParameterFilter { ($args[0..4] -join ' ') -eq '--directory /repo run polbot-corpus validate' }
    }

    It 'names the failed command without its options' {
        Mock uv { $global:LASTEXITCODE = 1 } -ModuleName Cli

        $call = { Invoke-Uv -Path '/repo' -Arguments 'polbot-corpus', 'index', '--in', 'build/corpus.jsonl' }

        $call | Should -Throw -ExpectedMessage 'uv run polbot-corpus index failed with exit code 1.'
    }
}
