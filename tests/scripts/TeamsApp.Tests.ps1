BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'Get-TeamsAppUpdateArgumentList' {
    BeforeAll {
        $script:appConfig = @{
            developer        = 'Made-up Developer'
            shortDescription = 'Een verzonnen korte omschrijving'
            longDescription  = 'Een verzonnen lange omschrijving.'
            accentColor      = '#4464EE'
            version          = '1.1.0'
        }
    }

    It 'sets scope, details and version, each as one --option=value argument' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig

        $arguments | Should -Be @(
            'app', 'update', 'made-up-app', '--scopes=personal',
            '--developer=Made-up Developer',
            '--short-description=Een verzonnen korte omschrijving',
            '--long-description=Een verzonnen lange omschrijving.',
            '--version=1.1.0'
        )
    }

    It 'passes both icons when both paths are given' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig -ColorIconPath '/x/color.png' -OutlineIconPath '/x/outline.png'

        $arguments[-2..-1] | Should -Be @('--color-icon=/x/color.png', '--outline-icon=/x/outline.png')
    }

    It 'passes only the icon whose path is given' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig -OutlineIconPath '/x/outline.png'

        $arguments | Should -Contain '--outline-icon=/x/outline.png'
        $arguments | Where-Object { $_ -like '--color-icon*' } | Should -BeNullOrEmpty
    }

    It 'passes no icon when no path is given' {
        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $appConfig -ColorIconPath '' -OutlineIconPath ''

        $arguments | Where-Object { $_ -like '--*icon*' } | Should -BeNullOrEmpty
    }

    It 'keeps a value that starts with a dash inside its argument' {
        $config = $appConfig.Clone()
        $config['developer'] = '-dash'

        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $config

        $arguments | Should -Contain '--developer=-dash'
    }

    It 'accepts a short description of exactly 80 characters' {
        $config = $appConfig.Clone()
        $config['shortDescription'] = 'a' * 80

        $arguments = Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $config

        $arguments | Should -Contain "--short-description=$('a' * 80)"
    }

    It 'refuses a short description of more than 80 characters' {
        $config = $appConfig.Clone()
        $config['shortDescription'] = 'a' * 81

        $call = { Get-TeamsAppUpdateArgumentList -TeamsAppId 'made-up-app' -AppConfig $config }

        $call | Should -Throw -ExpectedMessage '*81 characters; at most 80*'
    }
}

Describe 'Get-AccentColorArgumentList' {
    It 'sets the colour as JSON text, with --yes' {
        $arguments = Get-AccentColorArgumentList -TeamsAppId 'made-up-app' -AccentColor '#4464ee'

        $arguments | Should -Be @('app', 'manifest', 'update', 'made-up-app', '--set-json=accentColor="#4464ee"', '--yes')
    }

    It 'refuses <Color>' -ForEach @(
        @{ Color = '4464EE' }
        @{ Color = '#4464E' }
        @{ Color = '#4464EEF' }
        @{ Color = '#4464EG' }
        @{ Color = 'blue' }
        @{ Color = '' }
    ) {
        $call = { Get-AccentColorArgumentList -TeamsAppId 'made-up-app' -AccentColor $Color }

        $call | Should -Throw -ExpectedMessage '*expected # and six hexadecimal digits*'
    }
}
