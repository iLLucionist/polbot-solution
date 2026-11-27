# PSScriptAnalyzer settings of the repository: all default rules, plus the rules
# for PowerShell 7 syntax and the layout the scripts of C00 already follow.
# Run from the repository root, once per folder (-Path takes one path):
# Invoke-ScriptAnalyzer -Path scripts -Recurse -Settings ./PSScriptAnalyzerSettings.psd1
@{
    IncludeDefaultRules = $true
    Rules               = @{
        # Scripts run on PowerShell 7 on macOS and Windows (design §12.1).
        PSUseCompatibleSyntax      = @{ Enable = $true; TargetVersions = @('7.0') }

        # Layout: an opening brace on the line of its statement, else on a new line
        # after the closing brace, four spaces, spaces around operators; assignments
        # in a hashtable may be aligned.
        PSPlaceOpenBrace           = @{ Enable = $true; OnSameLine = $true; NewLineAfter = $true }
        PSPlaceCloseBrace          = @{ Enable = $true; NewLineAfter = $true }
        PSUseConsistentIndentation = @{ Enable = $true; IndentationSize = 4; Kind = 'space' }
        PSUseConsistentWhitespace  = @{ Enable = $true; IgnoreAssignmentOperatorInsideHashTable = $true }

        # PSUseCorrectCasing is left out: with -Recurse it fails now and then with
        # "Object reference not set to an instance of an object" (1.25.0).
    }
}
