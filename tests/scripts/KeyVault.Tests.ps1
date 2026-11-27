BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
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
        Mock az $fakeVaults -ModuleName Cli

        $result = Copy-VaultSecret @copy

        $result | Should -Be 'https://kv-new.vault.azure.net/secrets/bot-client-secret/1'
        Should -Invoke az -ModuleName Cli -Times 1 -ParameterFilter {
            $args[2] -eq 'set' -and $args -contains 'kv-new' -and $args -contains '--value=made-up-value'
        }
    }

    It 'stores nothing when the target already holds the same value' {
        $script:targetValue = 'made-up-value'
        Mock az $fakeVaults -ModuleName Cli

        $result = Copy-VaultSecret @copy

        $result | Should -Be 'https://kv-new.vault.azure.net/secrets/bot-client-secret/1'
        Should -Invoke az -ModuleName Cli -Times 0 -ParameterFilter { $args[2] -eq 'set' }
    }

    It 'stores a new version when the target holds another value' {
        $script:targetValue = 'older-made-up-value'
        Mock az $fakeVaults -ModuleName Cli

        $null = Copy-VaultSecret @copy

        Should -Invoke az -ModuleName Cli -Times 1 -ParameterFilter { $args[2] -eq 'set' -and $args -contains '--value=made-up-value' }
    }

    It 'never puts the value in its output' {
        $script:targetValue = ''
        Mock az $fakeVaults -ModuleName Cli

        $output = Copy-VaultSecret @copy *>&1 | Out-String

        $output | Should -Not -Match 'made-up-value'
    }

    It 'names the command and not the value when az fails' {
        Mock az { $global:LASTEXITCODE = ($args[2] -eq 'set') ? 1 : 0; ($args[2] -eq 'list') ? '[]' : '"made-up-value"' } -ModuleName Cli

        $call = { Copy-VaultSecret @copy }

        $call | Should -Throw -ExpectedMessage 'az keyvault secret set failed with exit code 1 after 1 attempt(s).'
    }

    It 'tries the first call on the target vault as often as asked' {
        $script:targetValue = ''
        $script:listCalls = 0
        $failFirstList = { if ($args[2] -eq 'list' -and ++$script:listCalls -eq 1) { $global:LASTEXITCODE = 1; return }; & $fakeVaults @args }
        Mock az $failFirstList -ModuleName Cli
        Mock Start-Sleep {} -ModuleName Cli

        $result = Copy-VaultSecret @copy -Attempts 5 -DelaySeconds 60

        $result | Should -Be 'https://kv-new.vault.azure.net/secrets/bot-client-secret/1'
        Should -Invoke az -ModuleName Cli -Times 2 -Exactly -ParameterFilter { $args[2] -eq 'list' }
    }
}
