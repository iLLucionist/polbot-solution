BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'Get-IndexListRequest' {
    It 'asks the indexes with a Search token and counts them' {
        $arguments = Get-IndexListRequest -SearchEndpoint 'https://srch-made-up.search.windows.net/'

        $arguments | Should -Be @(
            'rest', '--method', 'get',
            '--url', 'https://srch-made-up.search.windows.net/indexes?api-version=2026-10-01',
            '--resource', 'https://search.azure.com',
            '--query', 'length(value)'
        )
    }
}

Describe 'Get-EmbeddingRequest' {
    It 'posts to the v1 embeddings path with a Cognitive Services token' {
        $arguments = Get-EmbeddingRequest -OpenAiEndpoint 'https://aif-made-up.openai.azure.com/' -Deployment 'embed-made-up'

        $arguments[$arguments.IndexOf('--url') + 1] | Should -Be 'https://aif-made-up.openai.azure.com/openai/v1/embeddings'
        $arguments[$arguments.IndexOf('--resource') + 1] | Should -Be 'https://cognitiveservices.azure.com'
        $arguments[$arguments.IndexOf('--query') + 1] | Should -Be 'length(data[0].embedding)'
    }

    It 'names the deployment as the model in the body' {
        $arguments = Get-EmbeddingRequest -OpenAiEndpoint 'https://aif-made-up.openai.azure.com/' -Deployment 'embed-made-up'

        $body = $arguments[$arguments.IndexOf('--body') + 1] | ConvertFrom-Json
        $body.model | Should -Be 'embed-made-up'
    }
}

Describe 'Invoke-ReadinessCheck' {
    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'returns the index count and the vector length' {
        Mock az { $global:LASTEXITCODE = 0; ("$args" -like '*/indexes?*') ? '2' : '3072' } -ModuleName Cli

        $ready = Invoke-ReadinessCheck -SearchEndpoint 'https://srch-made-up.search.windows.net' -OpenAiEndpoint 'https://aif-made-up.openai.azure.com/' -EmbeddingDeployment 'embed-made-up'

        $ready.IndexCount | Should -Be 2
        $ready.VectorLength | Should -Be 3072
    }

    It 'waits a minute between attempts while a role does not work yet' {
        $script:calls = 0
        Mock az { $script:calls++; $global:LASTEXITCODE = ($script:calls -lt 3) ? 1 : 0; '0' } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName Cli

        $null = Invoke-ReadinessCheck -SearchEndpoint 'https://srch-made-up.search.windows.net' -OpenAiEndpoint 'https://aif-made-up.openai.azure.com/' -EmbeddingDeployment 'embed-made-up'

        Should -Invoke Start-Sleep -ModuleName Cli -Times 2 -Exactly -ParameterFilter { $Seconds -eq 60 }
    }

    It 'stops after ten failed attempts' {
        Mock az { $global:LASTEXITCODE = 1 } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName Cli

        $call = { Invoke-ReadinessCheck -SearchEndpoint 'https://srch-made-up.search.windows.net' -OpenAiEndpoint 'https://aif-made-up.openai.azure.com/' -EmbeddingDeployment 'embed-made-up' }

        $call | Should -Throw -ExpectedMessage 'az rest failed with exit code 1 after 10 attempt(s).'
    }
}
