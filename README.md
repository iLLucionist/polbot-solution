<h1><img src="assets/logo/polbot.svg" alt="" width="40" align="top"> PolBot</h1>

> **Work in progress.** PolBot is in opbouw (milestone M0). Wat hier staat
> werkt nog niet volledig en kan nog veranderen.

PolBot is een chatbot in Microsoft Teams waaraan medewerkers vragen stellen
over het beleid van hun organisatie. Beleid staat vaak verspreid over veel
documenten op veel plekken; PolBot zoekt in al die documenten tegelijk en
brengt de relevante stukken samen in één antwoord.

- Antwoorden komen alleen uit goedgekeurde beleidsdocumenten, met een link naar
  elke bron.
- Staat het antwoord niet in het beleid, of spreken bronnen elkaar tegen, dan
  zegt PolBot dat in plaats van iets te verzinnen.
- Een medewerker ziet alleen antwoorden uit documenten waar die toegang toe
  heeft.

PolBot is turnkey: een organisatie rolt het vanuit Git uit in de eigen Azure-
en Microsoft 365-omgeving, met eigen documenten. Deze repository bevat de
orchestrator, de corpustool, de infrastructuur en de deployscripts. Het ontwerp
en de backlog staan in de repository `polbot-design`.

## Uitrollen

Eerst de omgevingsconfiguratie. Git heeft daarvan een voorbeeld:
`config/environments/example.yaml`, met alle sleutels en plaatshouders. Het echte
bestand, `config/environments/<omgeving>.yaml`, bevat de waarden van de tenant en
staat daarom niet in Git. In een verse clone maakt dit commando het, met dezelfde
sleutels als het voorbeeld; tenant, subscription en je object ID zoekt het zelf op:

```bash
pwsh ./scripts/init-environment.ps1 -Environment sandbox
```

Neem je een omgeving over die al bestaat, kopieer dan haar bestand naar
`config/environments/`. Draai de registratie van de bot (`register-bot.ps1`) dan niet
opnieuw: met een leeg `botClientId` maakt die een tweede bot.

Eén commando rolt een omgeving uit, vanaf een gecommitte werkmap:

```bash
pwsh ./scripts/deploy.ps1 -Environment sandbox
```

Met `-WhatIf` toont het alleen wat het zou veranderen. Het draait de losse stappen
in `scripts/` na elkaar; elke stap kan ook alleen en twee keer draaien.

Wat vooraf op de machine en in de tenant moet staan: `docs/prerequisites.md`.
Commando's om te bouwen, te testen en te beheren: `docs/NOTES.md`.
