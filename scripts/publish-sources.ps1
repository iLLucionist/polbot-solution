<#
.SYNOPSIS
Publishes the source documents of one environment to Blob, under their corpus commit (design §13.7).
.DESCRIPTION
Uploads the source files and sidecars in documents/ of the corpus repository that
corpusPath names to the container sources of the Storage Account that the
foundation deployment reports, under <corpus-commit>/<path within documents>: what
is in the folder, committed or not; other files, such as .DS_Store, stay local.
One upload per file type. Blobs of the same commit are overwritten, so a second
run at the same commit gives the same blobs. The builder needs Storage Blob Data
Contributor on the container: right after deploy-foundation.ps1 that role can
still be taking effect, so each upload is tried up to five times, a minute apart.
With -WhatIf it uploads nothing.
.PARAMETER Environment
The environment key, for example sandbox.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Environment
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Load the base with -WhatIf off: powershell-yaml creates aliases as it loads, which
# -WhatIf would only announce. No #Requires -Modules: with it, pwsh -File (7.7) ends
# with exit code 0 even after exit 1.
$whatIf = $WhatIfPreference
$WhatIfPreference = $false
Import-Module "$PSScriptRoot/lib/PolBot.psd1" -Force
$WhatIfPreference = $whatIf
trap { Write-ScriptError -Script $PSCommandPath -ErrorRecord $_; exit 1 }

# Read the environment, the Storage Account from the foundation deployment, and the documents with their commit.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$config = Get-EnvironmentConfig -Environment $Environment
$account = Get-DeploymentOutput -Config $config -Deployment 'foundation' -Name 'storageAccountName'
$documents = Get-CorpusDocumentPath -Config $config -Root $root
$commit = (Get-GitCommit -Path $documents).Hash

# Upload them under that commit, one file type at a time: az takes one glob per call.
# The builder's role on the container can still be taking effect.
if ($PSCmdlet.ShouldProcess("$account/sources/$commit", "Upload the source files and sidecars of $documents")) {
    $count = 0
    foreach ($pattern in Get-SourceFilePattern) {
        $request = Get-SourceUploadRequest -StorageAccount $account -Subscription $config['subscriptionId'] -CorpusCommit $commit -DocumentPath $documents -Pattern $pattern
        $count += @(Invoke-Az -Arguments $request -Attempts 5 -DelaySeconds 60).Count
    }
    Write-Output "Published $count files to $account/sources/$commit/."
}
