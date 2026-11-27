BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'Format-ScriptError' {
    It 'gives the file name of the script and the message on one line' {
        $record = [System.Management.Automation.ErrorRecord]::new([Exception]::new('az group show failed with exit code 3 after 1 attempt(s).'), 'x', 'NotSpecified', $null)

        $line = Format-ScriptError -Script '/repo/scripts/deploy-app.ps1' -ErrorRecord $record

        $line | Should -Be 'deploy-app.ps1: az group show failed with exit code 3 after 1 attempt(s).'
    }
}
