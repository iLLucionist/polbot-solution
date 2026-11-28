BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"

    # What Get-PauseTarget returns for a made-up environment.
    function Get-MadeUpTarget {
        param([int] $MinReplicas = 1, [string] $SearchSku = 'basic')
        [pscustomobject]@{
            Environment       = 'sandbox'
            ResourceGroup     = 'rg-made-up'
            Subscription      = '00000000-0000-0000-0000-000000000001'
            ContainerAppId    = '/subscriptions/made-up/resourceGroups/rg-made-up/providers/Microsoft.App/containerApps/ca-made-up'
            MinReplicas       = $MinReplicas
            SearchServiceName = 'srch-made-up'
            SearchSku         = $SearchSku
        }
    }
}

Describe 'Get-PausePlan' {
    It 'scales a warm app to zero and deletes Search Basic' {
        $target = Get-MadeUpTarget

        $plan = Get-PausePlan -Target $target

        $plan.ScaleToZero | Should -BeTrue
        $plan.DeleteSearch | Should -BeTrue
    }

    It 'leaves Search on the tier free alone' {
        $target = Get-MadeUpTarget -SearchSku 'free'

        $plan = Get-PausePlan -Target $target

        $plan.DeleteSearch | Should -BeFalse
    }

    It 'changes nothing when the environment is paused already' {
        $target = Get-MadeUpTarget -MinReplicas 0 -SearchSku ''

        $plan = Get-PausePlan -Target $target

        $plan.ScaleToZero | Should -BeFalse
        $plan.DeleteSearch | Should -BeFalse
    }

    It 'keeps the target as it was' {
        $target = Get-MadeUpTarget

        $null = Get-PausePlan -Target $target

        $target.PSObject.Properties['ScaleToZero'] | Should -BeNullOrEmpty
    }
}

Describe 'Format-PausePlan' {
    It 'names the app, the Search service and the saving' {
        $plan = Get-PausePlan -Target (Get-MadeUpTarget)

        $lines = Format-PausePlan -Plan $plan

        $lines | Should -Contain '- Container App ca-made-up: minReplicas 1 -> 0 (about € 5 a month less)'
        $lines | Should -Contain '- Search service srch-made-up (basic): delete, with its index (about € 66 a month less)'
        $lines[-1] | Should -Be 'Resume with: pwsh ./scripts/deploy.ps1 -Environment sandbox'
    }

    It 'says so when Search is gone and the app is at zero already' {
        $plan = Get-PausePlan -Target (Get-MadeUpTarget -MinReplicas 0 -SearchSku '')

        $lines = Format-PausePlan -Plan $plan

        $lines | Should -Contain '- Container App ca-made-up: minReplicas is 0 already; nothing to change'
        $lines | Should -Contain '- Search service srch-made-up: gone already; nothing to delete'
    }

    It 'says that Search on the tier free stays' {
        $plan = Get-PausePlan -Target (Get-MadeUpTarget -SearchSku 'free')

        $lines = Format-PausePlan -Plan $plan

        $lines | Should -Contain '- Search service srch-made-up (free): costs nothing; it stays'
    }
}

Describe 'Test-PauseConfirmation' {
    It 'accepts the environment name' {
        Test-PauseConfirmation -Typed 'sandbox' -Environment 'sandbox' | Should -BeTrue
    }

    It 'refuses another name' {
        Test-PauseConfirmation -Typed 'sandbx' -Environment 'sandbox' | Should -BeFalse
    }

    It 'refuses the name in other capitals' {
        Test-PauseConfirmation -Typed 'Sandbox' -Environment 'sandbox' | Should -BeFalse
    }

    It 'refuses an empty answer' {
        Test-PauseConfirmation -Typed '' -Environment 'sandbox' | Should -BeFalse
    }
}

Describe 'Invoke-PausePlan' {
    BeforeEach {
        Mock az { $global:LASTEXITCODE = 0 } -ModuleName Cli
    }

    AfterEach {
        $global:LASTEXITCODE = 0
    }

    It 'scales the app to zero and deletes Search' {
        $plan = Get-PausePlan -Target (Get-MadeUpTarget)

        Invoke-PausePlan -Plan $plan

        Should -Invoke az -ModuleName Cli -Times 1 -ParameterFilter { $args[0] -eq 'containerapp' -and $args[1] -eq 'update' -and $args -contains '--min-replicas' }
        Should -Invoke az -ModuleName Cli -Times 1 -ParameterFilter { $args[0] -eq 'search' -and $args[2] -eq 'delete' -and $args -contains 'srch-made-up' }
    }

    It 'calls nothing when the plan changes nothing' {
        $plan = Get-PausePlan -Target (Get-MadeUpTarget -MinReplicas 0 -SearchSku '')

        Invoke-PausePlan -Plan $plan

        Should -Invoke az -ModuleName Cli -Times 0
    }
}
