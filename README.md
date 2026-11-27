# PolBot – solution

De code van PolBot: de orchestrator (een Teams-bot op Azure), de corpustool, de
infrastructuur en de deployscripts. Het ontwerp en de backlog staan in de
repository `polbot-design`.

## Uitrollen

Eén commando rolt een omgeving uit, vanaf een gecommitte werkmap:

```bash
pwsh ./scripts/deploy.ps1 -Environment sandbox
```

Met `-WhatIf` toont het alleen wat het zou veranderen. Het draait de losse stappen
in `scripts/` na elkaar; elke stap kan ook alleen en twee keer draaien.

Wat vooraf op de machine en in de tenant moet staan: `docs/prerequisites.md`.
Commando's om te bouwen, te testen en te beheren: `docs/NOTES.md`.
