<#
.SYNOPSIS
Builds the Search index of one environment from the corpus repository: validate, build, index (design §13.2).
.DESCRIPTION
Runs the three commands of polbot-corpus in order, from the root of this
repository, and stops at the first that fails: the tool ends with exit code 1 and
prints its own error. validate and build read documents/ of the corpus repository
that corpusPath names and write build/ here; index embeds the chunks and rebuilds
the index that .local/outputs.<env>.json names, so publish the sources of the same
corpus commit first (publish-sources.ps1). With -WhatIf it validates and builds,
and leaves the index as it is.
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

# Read the environment and find the documents.
$root = (Resolve-Path "$PSScriptRoot/..").Path
$config = Get-EnvironmentConfig -Environment $Environment
$documents = Get-CorpusDocumentPath -Config $config -Root $root

# Check the documents and write the chunks to build/; neither touches Azure.
Invoke-Uv -Path $root -Arguments 'polbot-corpus', 'validate', '--source', $documents
Invoke-Uv -Path $root -Arguments 'polbot-corpus', 'build', '--source', $documents, '--out', 'build'

# Embed the chunks and rebuild the index on the same name (design §13.2, "Regels").
if ($PSCmdlet.ShouldProcess($config['searchIndexName'], 'Rebuild the Search index')) {
    Invoke-Uv -Path $root -Arguments 'polbot-corpus', 'index', '--in', 'build/corpus.jsonl', '--environment', $Environment
}
