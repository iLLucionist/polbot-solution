# Copying a secret from one Key Vault to another without showing its value
# (design §12.4, "Een vault vervangen"). Generic.
# Uses Invoke-Az (Cli.psm1).

function Copy-VaultSecret {
    <#
    .SYNOPSIS
    Copies one secret from a Key Vault to another under the same name and returns the ID of the secret in the target.
    .DESCRIPTION
    For a vault that is replaced while the old one still exists (design §12.4, "Een
    vault vervangen"). The value stays inside this function: it is not returned,
    printed or written to a file. When the target already holds the same value
    nothing is stored, so a second run makes no new version. The caller needs Key
    Vault Secrets Officer on both vaults.
    .PARAMETER Subscription
    The subscription of both vaults.
    .PARAMETER SourceVault
    The name of the vault that holds the secret.
    .PARAMETER TargetVault
    The name of the vault that receives it.
    .PARAMETER Name
    The name of the secret, the same in both vaults.
    .PARAMETER Attempts
    How often to try the first call on the target vault: more than one right after
    the caller's role on it was granted, which can take minutes to work (design §12.4).
    .PARAMETER DelaySeconds
    How long to wait between two of those attempts.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)] [string] $Subscription,
        [Parameter(Mandatory)] [string] $SourceVault,
        [Parameter(Mandatory)] [string] $TargetVault,
        [Parameter(Mandatory)] [string] $Name,
        [ValidateRange(1, 10)] [int] $Attempts = 1,
        [ValidateRange(0, 600)] [int] $DelaySeconds = 30
    )

    # Read the value from the source.
    $byName = '--subscription', $Subscription, '--name', $Name
    $value = Invoke-Az -Arguments (@('keyvault', 'secret', 'show', '--vault-name', $SourceVault) + $byName + @('--query', 'value'))

    # Leave the target alone when it already holds this value. List first: show fails on a secret that is not there.
    $target = '--vault-name', $TargetVault, '--subscription', $Subscription
    $found = Invoke-Az -Arguments (@('keyvault', 'secret', 'list') + $target + @('--query', "[?name=='$Name'].id")) -Attempts $Attempts -DelaySeconds $DelaySeconds
    if ($found) {
        $current = Invoke-Az -Arguments (@('keyvault', 'secret', 'show', '--vault-name', $TargetVault) + $byName + @('--query', '{id:id, value:value}'))
        if ($current.value -ceq $value) { return $current.id }
    }

    # Store it. --value=... as one argument: az reads a value that starts with a dash as an option otherwise.
    return Invoke-Az -Arguments (@('keyvault', 'secret', 'set') + $target + @('--name', $Name, "--value=$value", '--query', 'id'))
}
