BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'Get-CorpusDocumentPath' {
    BeforeAll {
        $root = Join-Path $TestDrive 'polbot-solution'
        $null = New-Item -ItemType Directory -Path $root, (Join-Path $TestDrive 'corpus-made-up/documents')
    }

    It 'resolves a corpusPath relative to the root of this repository' {
        $path = Get-CorpusDocumentPath -Config @{ corpusPath = '../corpus-made-up' } -Root $root

        $path | Should -Be (Join-Path -Path $TestDrive -ChildPath 'corpus-made-up' -AdditionalChildPath 'documents')
    }

    It 'takes an absolute corpusPath as it is' {
        $path = Get-CorpusDocumentPath -Config @{ corpusPath = (Join-Path $TestDrive 'corpus-made-up') } -Root $root

        $path | Should -Be (Join-Path -Path $TestDrive -ChildPath 'corpus-made-up' -AdditionalChildPath 'documents')
    }

    It 'stops when the corpus repository has no documents folder' {
        $call = { Get-CorpusDocumentPath -Config @{ corpusPath = '../no-corpus' } -Root $root }

        $call | Should -Throw -ExpectedMessage "No folder $(Join-Path -Path $TestDrive -ChildPath 'no-corpus' -AdditionalChildPath 'documents'); check corpusPath in the environment file."
    }
}

Describe 'Get-SourceFilePattern' {
    # The corpus tool holds its file types in discover.py; publishing must take the same ones.
    It 'gives the source file types and the sidecar type of the corpus tool' {
        $discover = Get-Content "$PSScriptRoot/../../corpus/src/polbot_corpus/discover.py" -Raw
        $sources = [regex]::Match($discover, 'SOURCE_SUFFIXES = \(([^)]*)\)').Groups[1].Value
        $sidecar = [regex]::Match($discover, 'SIDECAR_SUFFIX = "([^"]*)"').Groups[1].Value
        $suffixes = @([regex]::Matches($sources, '"([^"]*)"').ForEach({ $_.Groups[1].Value })) + $sidecar

        $patterns = Get-SourceFilePattern

        $patterns | Should -Be @($suffixes.ForEach({ "*$_" }))
    }

    It 'leaves out hidden files such as .DS_Store' {
        $patterns = Get-SourceFilePattern

        $patterns.Where({ '.DS_Store' -like $_ }) | Should -BeNullOrEmpty
    }
}

Describe 'Get-SourceUploadRequest' {
    BeforeAll {
        $script:request = Get-SourceUploadRequest -StorageAccount 'stmadeup01' -Subscription '00000000-0000-0000-0000-000000000002' -CorpusCommit '12c5cc8made' -DocumentPath '/corpus/documents' -Pattern '*.docx'
    }

    It 'uploads the documents folder to the container sources' {
        $script:request[0..2] | Should -Be @('storage', 'blob', 'upload-batch')
        $script:request[$script:request.IndexOf('--source') + 1] | Should -Be '/corpus/documents'
        $script:request[$script:request.IndexOf('--destination') + 1] | Should -Be 'sources'
        $script:request[$script:request.IndexOf('--account-name') + 1] | Should -Be 'stmadeup01'
    }

    # PowerShell expands a separate *.docx against the current folder on macOS and Linux.
    It 'uploads only the files of the given type, with the glob in the same argument as --pattern' {
        $script:request | Should -Contain '--pattern=*.docx'
    }

    It 'puts every blob under the corpus commit' {
        $script:request[$script:request.IndexOf('--destination-path') + 1] | Should -Be '12c5cc8made'
    }

    It 'signs in with an Entra token, not a key' {
        $script:request[$script:request.IndexOf('--auth-mode') + 1] | Should -Be 'login'
    }

    It 'overwrites, so a second run at the same commit succeeds' {
        $script:request | Should -Contain '--overwrite'
    }
}
