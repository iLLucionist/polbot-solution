BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'Get-GitCommit' {
    BeforeAll {
        # git as a tree on a made-up commit, with the lines of git status that the test puts in $status.
        $script:fakeGit = {
            $global:LASTEXITCODE = 0
            if ($args -contains 'rev-parse') { return '0123456789abcdef0123456789abcdef01234567' }
            return $script:status
        }
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'gives the full hash and a clean tree when git status prints nothing' {
        $script:status = @()
        Mock git $fakeGit -ModuleName Cli

        $commit = Get-GitCommit -Path '/repo'

        $commit.Hash | Should -Be '0123456789abcdef0123456789abcdef01234567'
        $commit.IsDirty | Should -BeFalse
    }

    It 'counts a changed file as a dirty tree' {
        $script:status = @(' M scripts/deploy-app.ps1')
        Mock git $fakeGit -ModuleName Cli

        $commit = Get-GitCommit -Path '/repo'

        $commit.IsDirty | Should -BeTrue
    }

    It 'counts a file git does not track as a dirty tree' {
        $script:status = @('?? new-file.txt')
        Mock git $fakeGit -ModuleName Cli

        $commit = Get-GitCommit -Path '/repo'

        $commit.IsDirty | Should -BeTrue
    }
}
