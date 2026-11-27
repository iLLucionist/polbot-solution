BeforeAll {
    # Remove, then import, instead of -Force: in one Pester run -Force left later files
    # calling the functions of the first import, and their mocks of az missed them.
    Get-Module PolBot | Remove-Module
    Import-Module "$PSScriptRoot/../../scripts/lib/PolBot.psd1"
}

Describe 'ConvertFrom-DeploymentOutput' {
    It 'gives each output by name with its value' {
        $outputs = '{"registryName": {"type": "String", "value": "crmadeup"}, "keyVaultName": {"type": "String", "value": "kv-made-up"}}' | ConvertFrom-Json

        $values = ConvertFrom-DeploymentOutput -Outputs $outputs

        $values.Keys | Should -Be @('registryName', 'keyVaultName')
        $values.keyVaultName | Should -Be 'kv-made-up'
    }

    It 'gives nothing for a template without outputs' {
        $values = ConvertFrom-DeploymentOutput -Outputs $null

        $values.Count | Should -Be 0
    }
}

Describe 'Get-LocalAppValue' {
    It 'gives the tenant, the builder, the allowlist and the index name of the environment' {
        $config = [ordered]@{ tenantId = 't'; builderObjectId = 'b'; allowedUserObjectIds = @('u1', 'u2'); searchIndexName = 'i'; cpu = '0.25' }

        $values = Get-LocalAppValue -Config $config

        $values.Keys | Should -Be @('tenantId', 'builderObjectId', 'allowedUserObjectIds', 'searchIndexName')
        $values.allowedUserObjectIds | Should -Be @('u1', 'u2')
    }

    It 'keeps one allowed user as a list in the JSON' {
        $config = [ordered]@{ tenantId = 't'; builderObjectId = 'b'; allowedUserObjectIds = @('u1'); searchIndexName = 'i' }

        $json = Get-LocalAppValue -Config $config | ConvertTo-Json -Compress

        $json | Should -BeLike '*"allowedUserObjectIds":`["u1"`]*'
    }

    It 'keeps an empty allowlist as an empty list in the JSON' {
        $config = [ordered]@{ tenantId = 't'; builderObjectId = 'b'; allowedUserObjectIds = @(); searchIndexName = 'i' }

        $json = Get-LocalAppValue -Config $config | ConvertTo-Json -Compress

        $json | Should -BeLike '*"allowedUserObjectIds":`[`]*'
    }
}

Describe 'Merge-LocalOutput' {
    It 'replaces the given sections whole and keeps the others' {
        $current = [ordered]@{ environment = @{ tenantId = 'old' }; foundation = @{ registryName = 'cr'; removedOutput = 'x' }; app = @{ fqdn = 'f' } }
        $sections = [ordered]@{ environment = @{ tenantId = 'new' }; foundation = @{ registryName = 'cr' } }

        $merged = Merge-LocalOutput -Current $current -Sections $sections

        $merged.environment.tenantId | Should -Be 'new'
        $merged.foundation.Keys | Should -Be @('registryName')
        $merged.app.fqdn | Should -Be 'f'
    }

    It 'starts from nothing before the first deployment' {
        $merged = Merge-LocalOutput -Current ([ordered]@{}) -Sections ([ordered]@{ app = @{ fqdn = 'f' } })

        $merged.Keys | Should -Be @('app')
    }
}
