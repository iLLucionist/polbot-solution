# The base of the deploy scripts (design §12.4, "De basis"): one module with
# one entry. A script imports this manifest and nothing else; behind it is one
# file per subject, generic ones first, then the ones that fill in PolBot's values.
@{
    ModuleVersion     = '1.0.0'
    GUID              = '5b8f3c2e-7a41-4d0b-9c6e-2f1a8d4e6b93'
    Description       = 'Shared functions of the PolBot deploy scripts.'
    PowerShellVersion = '7.0'
    RequiredModules   = @('powershell-yaml')
    NestedModules     = @(
        'Cli.psm1',
        'ScriptError.psm1',
        'WhatIf.psm1',
        'KeyVault.psm1',
        'DotEnv.psm1',
        'Git.psm1',
        'ContainerImage.psm1',
        'Config.psm1',
        'EnvironmentFile.psm1',
        'Deployment.psm1',
        'LocalOutput.psm1',
        'Assignments.psm1',
        'Readiness.psm1',
        'ContainerAppReadiness.psm1',
        'Pause.psm1',
        'TeamsApp.psm1',
        'Corpus.psm1'
    )
    FunctionsToExport = @(
        'Get-CommandName',
        'Invoke-Az',
        'Invoke-Git',
        'Invoke-TeamsCli',
        'Invoke-Uv',
        'Format-ScriptError',
        'Write-ScriptError',
        'Get-ResourceType',
        'Get-DeltaKind',
        'Expand-WhatIfDelta',
        'ConvertTo-WhatIfLine',
        'Get-WhatIfSummary',
        'Format-WhatIfVerdict',
        'Format-WhatIfReport',
        'Invoke-WhatIf',
        'Copy-VaultSecret',
        'Get-EnvFileValue',
        'Get-GitCommit',
        'Get-ImageTag',
        'Test-ImageTag',
        'Get-ConfigFile',
        'Get-NamingConfigError',
        'Get-NamingConfig',
        'Get-EnvironmentConfigError',
        'Get-EnvironmentConfig',
        'Get-ApplicationConfigError',
        'Get-ApplicationConfig',
        'Get-ResourceGroupName',
        'Get-RegionConfig',
        'Get-EnvironmentStartValue',
        'ConvertTo-EnvironmentYaml',
        'Read-Choice',
        'Initialize-ResourceGroup',
        'Get-DeploymentOutput',
        'ConvertFrom-DeploymentOutput',
        'Get-LocalAppValue',
        'Merge-LocalOutput',
        'Save-LocalOutput',
        'Get-AssignmentError',
        'Select-Assignment',
        'Get-RoleDefinitionName',
        'Export-AssignmentFile',
        'Test-BuilderAssignment',
        'Get-IndexListRequest',
        'Get-EmbeddingRequest',
        'Invoke-ReadinessCheck',
        'Get-DeployedResourceId',
        'Test-LatestRevisionServing',
        'Wait-LatestRevision',
        'Get-RevisionFqdn',
        'Get-HttpStatusCode',
        'Invoke-ContainerAppReadinessCheck',
        'Get-PauseTarget',
        'Get-PausePlan',
        'Format-PausePlan',
        'Test-PauseConfirmation',
        'Invoke-PausePlan',
        'Get-TeamsAppUpdateArgumentList',
        'Get-AccentColorArgumentList',
        'Get-CorpusDocumentPath',
        'Get-SourceFilePattern',
        'Get-SourceUploadRequest'
    )
    CmdletsToExport   = @()
    VariablesToExport = @()
    AliasesToExport   = @()
}
