# The source documents of the corpus repository: where they are, which files go to
# Blob, and the az call that publishes them under their corpus commit (design §13.7).
# Specific: knows corpusPath, the file types of the corpus tool and the container sources.
# Uses no other module.

function Get-CorpusDocumentPath {
    <#
    .SYNOPSIS
    Returns the full path of documents/ in the corpus repository that the environment names.
    .DESCRIPTION
    corpusPath is relative to the root of this repository, such as ../polbot-source-corpus,
    or absolute. A missing folder stops here, before anything is published or built.
    .PARAMETER Config
    The environment configuration: corpusPath.
    .PARAMETER Root
    The root of this repository.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [System.Collections.IDictionary] $Config,
        [Parameter(Mandatory)] [string] $Root
    )

    $path = [System.IO.Path]::GetFullPath((Join-Path $Config['corpusPath'] 'documents'), $Root)
    if (-not (Test-Path $path -PathType Container)) { throw "No folder $path; check corpusPath in the environment file." }
    return $path
}

function Get-SourceFilePattern {
    <#
    .SYNOPSIS
    Returns one glob per file type that is published: the source files and sidecars that polbot-corpus validate accepts.
    .DESCRIPTION
    Anything else in documents/, such as .DS_Store, stays local. The types mirror
    SOURCE_SUFFIXES and SIDECAR_SUFFIX in corpus/src/polbot_corpus/discover.py; a
    Pester test keeps the two the same. In a glob of az, * also matches the / between
    folders, so *.docx finds cao/cao.docx.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param()

    return [string[]] @('*.pdf', '*.docx', '*.md', '*.yml')
}

function Get-SourceUploadRequest {
    <#
    .SYNOPSIS
    Returns the az arguments that upload the files of one type from documents/ to the container sources under <corpus-commit>/, with an Entra token.
    .DESCRIPTION
    The command of design §13.7, with --pattern for one file type: az takes one glob
    per call. The glob goes as one argument, --pattern=*.docx: on macOS and Linux
    PowerShell expands a separate *.md against the current folder before az sees it
    (README.md in the repository root), also when it comes from a variable. Without
    --overwrite a second run at the same commit fails with ResourceExistsError; with
    it the same commit gives the same blobs.
    .PARAMETER StorageAccount
    The name of the Storage Account, the output storageAccountName of the foundation.
    .PARAMETER Subscription
    The subscription of the environment.
    .PARAMETER CorpusCommit
    The commit of the corpus repository: the first part of every blob path.
    .PARAMETER DocumentPath
    The documents/ folder of the corpus repository.
    .PARAMETER Pattern
    The glob of one file type, from Get-SourceFilePattern.
    #>
    [CmdletBinding()]
    [OutputType([string[]])]
    param(
        [Parameter(Mandatory)] [string] $StorageAccount,
        [Parameter(Mandatory)] [string] $Subscription,
        [Parameter(Mandatory)] [string] $CorpusCommit,
        [Parameter(Mandatory)] [string] $DocumentPath,
        [Parameter(Mandatory)] [string] $Pattern
    )

    return [string[]] @(
        'storage', 'blob', 'upload-batch', '--auth-mode', 'login',
        '--account-name', $StorageAccount, '--subscription', $Subscription,
        '--destination', 'sources', '--destination-path', $CorpusCommit,
        '--source', $DocumentPath, "--pattern=$Pattern", '--overwrite'
    )
}
