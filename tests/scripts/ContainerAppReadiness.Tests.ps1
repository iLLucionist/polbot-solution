BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"

    $script:appId = '/subscriptions/made-up/resourceGroups/rg-made-up/providers/Microsoft.App/containerApps/ca-made-up'

    # The revision state as az containerapp show returns it for the query of Wait-LatestRevision.
    function Get-StateJson {
        param([string] $Latest, [string] $Ready, [string] $Traffic = '[{"latestRevision": true, "weight": 100}]')
        "{""latest"": ""$Latest"", ""ready"": ""$Ready"", ""traffic"": $Traffic}"
    }
}

Describe 'Get-DeployedResourceId' {
    It 'returns the ID of the one resource of the type' {
        $resources = @(
            [pscustomobject]@{ id = $script:appId }
            [pscustomobject]@{ id = '/subscriptions/made-up/resourceGroups/rg-made-up/providers/Microsoft.BotService/botServices/bot-made-up' }
            [pscustomobject]@{ id = '/subscriptions/made-up/resourceGroups/rg-made-up/providers/Microsoft.BotService/botServices/bot-made-up/channels/MsTeamsChannel' }
        )

        $id = Get-DeployedResourceId -OutputResources $resources -ResourceType 'Microsoft.App/containerApps'

        $id | Should -Be $script:appId
    }

    It 'does not take a child resource for its parent type' {
        $resources = @([pscustomobject]@{ id = '/subscriptions/made-up/resourceGroups/rg-made-up/providers/Microsoft.BotService/botServices/bot-made-up/channels/MsTeamsChannel' })

        $call = { Get-DeployedResourceId -OutputResources $resources -ResourceType 'Microsoft.BotService/botServices' }

        $call | Should -Throw -ExpectedMessage 'The deployment reports 0 resources of type Microsoft.BotService/botServices; expected one.'
    }

    It 'stops when the type occurs twice' {
        $resources = @([pscustomobject]@{ id = $script:appId }, [pscustomobject]@{ id = "$($script:appId)-two" })

        $call = { Get-DeployedResourceId -OutputResources $resources -ResourceType 'Microsoft.App/containerApps' }

        $call | Should -Throw -ExpectedMessage 'The deployment reports 2 resources of type Microsoft.App/containerApps; expected one.'
    }
}

Describe 'Test-LatestRevisionServing' {
    It 'is true when the newest revision is ready and the latest revision gets the traffic' {
        $state = Get-StateJson -Latest 'ca--2' -Ready 'ca--2' | ConvertFrom-Json

        Test-LatestRevisionServing -State $state | Should -BeTrue
    }

    It 'is false while the old revision is still the ready one' {
        $state = Get-StateJson -Latest 'ca--2' -Ready 'ca--1' | ConvertFrom-Json

        Test-LatestRevisionServing -State $state | Should -BeFalse
    }

    It 'is true when the traffic names the newest revision' {
        $state = Get-StateJson -Latest 'ca--2' -Ready 'ca--2' -Traffic '[{"revisionName": "ca--2", "weight": 100}]' | ConvertFrom-Json

        Test-LatestRevisionServing -State $state | Should -BeTrue
    }

    It 'is false when all traffic goes to another revision by name' {
        $state = Get-StateJson -Latest 'ca--2' -Ready 'ca--2' -Traffic '[{"revisionName": "ca--1", "weight": 100}, {"revisionName": "ca--2", "weight": 0}]' | ConvertFrom-Json

        Test-LatestRevisionServing -State $state | Should -BeFalse
    }

    It 'is false without traffic' {
        $state = Get-StateJson -Latest 'ca--2' -Ready 'ca--2' -Traffic 'null' | ConvertFrom-Json

        Test-LatestRevisionServing -State $state | Should -BeFalse
    }

    It 'is false before the app has a revision' {
        $state = Get-StateJson -Latest '' -Ready '' | ConvertFrom-Json

        Test-LatestRevisionServing -State $state | Should -BeFalse
    }
}

Describe 'Get-HttpStatusCode' {
    It 'shows no progress bar, which a terminal draws as blank lines' {
        Mock Invoke-WebRequest { [pscustomobject]@{ StatusCode = 200 } } -ModuleName ContainerAppReadiness

        $null = Get-HttpStatusCode -Uri 'https://ca-made-up.example/health/ready'

        Should -Invoke Invoke-WebRequest -ModuleName ContainerAppReadiness -Times 1 -Exactly -ParameterFilter { $ProgressAction -eq 'SilentlyContinue' }
    }
}

Describe 'Invoke-ContainerAppReadinessCheck' {
    BeforeAll {
        # az answers the revision state, or the host name of the revision it is asked about.
        function Get-AzAnswer {
            param([string] $Arguments, [string] $Ready)
            if ($Arguments -like 'containerapp revision show *') { return '"' + $Arguments.Split(' ')[6] + '.made-up.example"' }
            Get-StateJson -Latest 'ca--2' -Ready $Ready
        }
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'returns the revision when it gets the traffic and answers 200' {
        Mock az { $global:LASTEXITCODE = 0; Get-AzAnswer -Arguments "$args" -Ready 'ca--2' } -ModuleName Cli
        Mock Invoke-WebRequest { [pscustomobject]@{ StatusCode = 200 } } -ModuleName ContainerAppReadiness

        $ready = Invoke-ContainerAppReadinessCheck -AppId $script:appId -ReadinessPath '/health/ready' -Attempts 3 -DelaySeconds 15

        $ready.Revision | Should -Be 'ca--2'
        $ready.Uri | Should -Be 'https://ca--2.made-up.example/health/ready'
    }

    It 'asks the readiness path at the address of the new revision, not of the app' {
        Mock az { $global:LASTEXITCODE = 0; Get-AzAnswer -Arguments "$args" -Ready 'ca--2' } -ModuleName Cli
        Mock Invoke-WebRequest { [pscustomobject]@{ StatusCode = 200 } } -ModuleName ContainerAppReadiness

        $null = Invoke-ContainerAppReadinessCheck -AppId $script:appId -ReadinessPath '/health/ready' -Attempts 1 -DelaySeconds 0

        Should -Invoke az -ModuleName Cli -Times 1 -Exactly -ParameterFilter {
            "$args" -like "containerapp revision show --ids $($script:appId) --revision ca--2 --query properties.fqdn*"
        }
        Should -Invoke Invoke-WebRequest -ModuleName ContainerAppReadiness -Times 1 -Exactly -ParameterFilter { $Uri -eq 'https://ca--2.made-up.example/health/ready' }
    }

    It 'asks the address only after the new revision gets the traffic' {
        $script:looks = 0
        Mock az {
            $global:LASTEXITCODE = 0
            if ("$args" -like 'containerapp show *') { $script:looks++ }
            Get-AzAnswer -Arguments "$args" -Ready (($script:looks -lt 3) ? 'ca--1' : 'ca--2')
        } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName ContainerAppReadiness
        Mock Invoke-WebRequest { $script:looksBeforeRequest = $script:looks; [pscustomobject]@{ StatusCode = 200 } } -ModuleName ContainerAppReadiness

        $null = Invoke-ContainerAppReadinessCheck -AppId $script:appId -ReadinessPath '/health/ready' -Attempts 5 -DelaySeconds 15

        $script:looksBeforeRequest | Should -Be 3
        Should -Invoke Start-Sleep -ModuleName ContainerAppReadiness -Times 2 -Exactly -ParameterFilter { $Seconds -eq 15 }
    }

    It 'asks az only the revision names and the traffic of the app' {
        Mock az { $global:LASTEXITCODE = 0; Get-AzAnswer -Arguments "$args" -Ready 'ca--2' } -ModuleName Cli
        Mock Invoke-WebRequest { [pscustomobject]@{ StatusCode = 200 } } -ModuleName ContainerAppReadiness

        $null = Invoke-ContainerAppReadinessCheck -AppId $script:appId -ReadinessPath '/health/ready' -Attempts 1 -DelaySeconds 0

        Should -Invoke az -ModuleName Cli -Times 1 -Exactly -ParameterFilter {
            "$args" -like "containerapp show --ids $($script:appId) --query {latest: properties.latestRevisionName, ready: properties.latestReadyRevisionName, traffic: properties.configuration.ingress.traffic}*"
        }
    }

    It 'stops when the new revision never becomes ready, without asking the address' {
        Mock az { $global:LASTEXITCODE = 0; Get-AzAnswer -Arguments "$args" -Ready 'ca--1' } -ModuleName Cli
        Mock Start-Sleep {} -ModuleName ContainerAppReadiness
        Mock Invoke-WebRequest { [pscustomobject]@{ StatusCode = 200 } } -ModuleName ContainerAppReadiness

        $call = { Invoke-ContainerAppReadinessCheck -AppId $script:appId -ReadinessPath '/health/ready' -Attempts 3 -DelaySeconds 15 }

        $call | Should -Throw -ExpectedMessage 'Revision ca--2 is not the ready revision with traffic after 3 attempt(s); the ready revision is ca--1. Its system logs say why.'
        Should -Invoke Invoke-WebRequest -ModuleName ContainerAppReadiness -Times 0 -Exactly
    }

    It 'fails when the revision answers <_>' -ForEach 404, 503 {
        $script:status = $_
        Mock az { $global:LASTEXITCODE = 0; Get-AzAnswer -Arguments "$args" -Ready 'ca--2' } -ModuleName Cli
        Mock Invoke-WebRequest { [pscustomobject]@{ StatusCode = $script:status } } -ModuleName ContainerAppReadiness

        $call = { Invoke-ContainerAppReadinessCheck -AppId $script:appId -ReadinessPath '/health/ready' -Attempts 1 -DelaySeconds 0 }

        $call | Should -Throw -ExpectedMessage "https://ca--2.made-up.example/health/ready answered $_ on revision ca--2; expected 200."
    }
}
