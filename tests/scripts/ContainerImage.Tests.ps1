BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"

    $script:hash = '0123456789abcdef0123456789abcdef01234567'
}

Describe 'Get-ImageTag' {
    It 'gives the first seven characters of the hash for a clean tree' {
        $tag = Get-ImageTag -CommitHash $hash -IsDirty $false -Now ([datetime]::new(2026, 11, 27, 21, 30, 5, [DateTimeKind]::Utc))

        $tag | Should -Be '0123456'
    }

    It 'gives the same tag for the same clean commit at another time' {
        $first = Get-ImageTag -CommitHash $hash -IsDirty $false -Now ([datetime]::new(2026, 11, 27, 9, 0, 0, [DateTimeKind]::Utc))
        $second = Get-ImageTag -CommitHash $hash -IsDirty $false -Now ([datetime]::new(2026, 11, 28, 17, 0, 0, [DateTimeKind]::Utc))

        $second | Should -Be $first
    }

    It 'adds the time in UTC for a tree with changes' {
        $tag = Get-ImageTag -CommitHash $hash -IsDirty $true -Now ([datetime]::new(2026, 11, 27, 21, 30, 5, [DateTimeKind]::Utc))

        $tag | Should -Be '0123456-20261127213005'
    }

    It 'turns local time into UTC for a tree with changes' {
        $now = [datetimeoffset]::new(2026, 11, 27, 22, 30, 5, [timespan]::FromHours(1)).LocalDateTime

        $tag = Get-ImageTag -CommitHash $hash -IsDirty $true -Now $now

        $tag | Should -Be '0123456-20261127213005'
    }
}

Describe 'Test-ImageTag' {
    BeforeAll {
        # az as a registry with the repositories and tags the test puts in $repositories and $tags.
        $script:fakeRegistry = {
            $global:LASTEXITCODE = 0
            if ($args[2] -eq 'list') { return ConvertTo-Json @($script:repositories) }
            $wanted = $args[[array]::IndexOf($args, '--query') + 1] -replace "^\[\?@=='(.*)'\]$", '$1'
            return ConvertTo-Json @($script:tags | Where-Object { $_ -eq $wanted })
        }
        $script:image = @{ Registry = 'crmadeup'; Subscription = '00000000-0000-0000-0000-000000000001'; Repository = 'orchestrator' }
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'finds a tag that the repository holds' {
        $script:repositories = @('orchestrator'); $script:tags = @('f152d04', '0123456')
        Mock az $fakeRegistry -ModuleName Cli

        $found = Test-ImageTag @image -Tag '0123456'

        $found | Should -BeTrue
    }

    It 'finds no tag that the repository lacks' {
        $script:repositories = @('orchestrator'); $script:tags = @('f152d04')
        Mock az $fakeRegistry -ModuleName Cli

        $found = Test-ImageTag @image -Tag '0123456'

        $found | Should -BeFalse
    }

    It 'finds no tag and asks for no tags when the repository does not exist yet' {
        $script:repositories = @(); $script:tags = @()
        Mock az $fakeRegistry -ModuleName Cli

        $found = Test-ImageTag @image -Tag '0123456'

        $found | Should -BeFalse
        Should -Invoke az -ModuleName Cli -Times 0 -Exactly -ParameterFilter { $args[2] -eq 'show-tags' }
    }
}
