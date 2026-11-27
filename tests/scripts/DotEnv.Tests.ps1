BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'Get-EnvFileValue' {
    It 'returns the value of the key' {
        $lines = 'CLIENT_ID=made-up-id', 'CLIENT_SECRET=made~up.Value_1', 'TENANT_ID=made-up-tenant'

        $value = Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET'

        $value | Should -Be 'made~up.Value_1'
    }

    It 'leaves out quotes around the value' {
        $lines = @('CLIENT_SECRET="-made~up.Value_2"')

        $value = Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET'

        $value | Should -Be '-made~up.Value_2'
    }

    It 'fails when the key is missing' {
        $lines = @('CLIENT_ID=made-up-id')

        $call = { Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET' }

        $call | Should -Throw -ExpectedMessage 'Expected one line CLIENT_SECRET= in the file, found 0.'
    }

    It 'fails when the key is there twice, without showing a value' {
        $lines = 'CLIENT_SECRET=made-up-one', 'CLIENT_SECRET=made-up-two'

        $call = { Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET' }

        $call | Should -Throw -ExpectedMessage 'Expected one line CLIENT_SECRET= in the file, found 2.'
    }

    It 'fails when the value is empty' {
        $lines = @('CLIENT_SECRET=')

        $call = { Get-EnvFileValue -Lines $lines -Name 'CLIENT_SECRET' }

        $call | Should -Throw -ExpectedMessage 'CLIENT_SECRET is empty in the file.'
    }
}
