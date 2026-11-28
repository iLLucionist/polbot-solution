---
title: PolBot – voorwaarden en stap 0
doel: De stappen om de echo-bot vanaf een lege subscription in Teams te krijgen, zodat ze te herhalen zijn
bijgewerkt: 2026-11-27
design_version: "0.31"
---

# Voorwaarden en stap 0

Dit zijn de stappen van PBI M0-C00, in de volgorde waarin ze op 26 en 27 november
2026 zijn uitgevoerd voor de omgeving `sandbox`. De achtergrond staat in het design
(§4.1, §12.4, §12.5, §17 stap 0); de commando's om te bekijken en terug te draaien
staan in `docs/NOTES.md`. Draai alles vanuit `~/Projects/polbot-solution`.

## 1. Eenmalig: wat buiten de resourcegroep ligt

Deze stappen vragen rechten op de tenant of de subscription en kunnen tijd kosten.
Begin er de avond vóór de bouw mee.

1. **Gereedschap op de bouwmachine.** PowerShell 7 met de modules
   `powershell-yaml`, `Pester` en `PSScriptAnalyzer`
   (`Install-Module Pester, PSScriptAnalyzer -Scope CurrentUser`; de bootstrap
   installeert alleen `powershell-yaml`), Azure CLI met Bicep, Node.js 22.12 of
   nieuwer met de Teams CLI (`npm install -g @microsoft/teams.cli`, versie 3.1 of
   nieuwer), Python met `uv`. Optioneel een container-runtime om de image lokaal te
   proberen (Colima; zie `docs/NOTES.md`).
2. **De subscription: alleen bij een nieuwe subscription of omgeving.** Voor
   `sub-polbot-poc` is dit gedaan op 26 en 27 november 2026; bij een uitrol in de
   bestaande subscription sla je het over. Volgens design §12.5 registreert
   `polbot-design/scripts/bootstrap-subscription.ps1` de resource providers,
   installeert het Bicep en `powershell-yaml` en controleert het modellen en
   quotum (het script staat nog in de designrepo, N-05). Controleer daarna
   `Microsoft.KeyVault` apart: op 27 november 2026 stond die nog op
   `NotRegistered`. `az provider register --namespace Microsoft.KeyVault`, dan geeft
   `az provider show --namespace Microsoft.KeyVault --query registrationState`
   `Registered`.
3. **Aanmelden op dezelfde tenant.** `az login` en `teams login`, daarna
   `teams status`. Goed als er staat: `Sideloading: enabled`,
   `Azure CLI: connected` en `Tenant: matches Teams login`.
4. **Custom apps uploaden in Teams** (design §12.5, controle 2). Staat er bij
   `teams status` `disabled` of `not allowed for your account`, zet dan in het
   Teams-beheercentrum (admin.teams.microsoft.com):
   - Teams apps → Manage apps → Org-wide app settings → Custom apps: aan;
   - Teams apps → Setup policies → Global → "Upload custom apps": aan.

   Wacht tot het doorwerkt (uren). **Blijft `not allowed for your account` staan**
   terwijl het in Global aanstaat: maak een eigen setup policy met "Upload custom
   apps" aan (Teams apps → Setup policies → Add) en wijs het direct toe aan het
   account waarmee je in Teams zit (Users → Manage users → de gebruiker →
   Policies → Edit). Op 27 november 2026 stond de instelling in Global ongeveer
   negentien uur aan zonder effect; kort na het toewijzen van een eigen beleid kon
   de app worden toegevoegd. Zonder dit recht weigert Teams de installatie met
   "Permissions needed".
5. **Rechten.** Owner op de subscription of de resourcegroep, en het recht om een
   app registration aan te maken (op een eigen tenant ben je beheerder).

## 2. Stap 0 in volgorde

Elke uitrol heeft eerst een `-WhatIf`; lees die voordat je zonder uitrolt. Een
image-tag is de korte commit-hash op een schone werkmap (`git rev-parse --short HEAD`).

1. **Omgevingsconfiguratie.**
   `pwsh ./scripts/init-environment.ps1 -Environment sandbox` vraagt tenant,
   subscription en je object ID zelf op, vraagt de rest met een voorstel en schrijft
   `config/environments/sandbox.yaml` na bevestiging. Het bestand is lokaal en staat
   niet in Git; `config/environments/example.yaml` toont de sleutels. Neem je een
   bestaande omgeving over, kopieer dan haar bestand naar `config/environments/` in
   plaats van dit script te draaien, en sla stap 4 en 5 over: een tweede registratie
   maakt een tweede bot.
2. **Foundation.** `pwsh ./scripts/deploy-foundation.ps1 -Environment sandbox -WhatIf`,
   daarna zonder `-WhatIf`: resourcegroep, registry, identiteit, Log Analytics,
   Container Apps-omgeving en Key Vault met hun rollen. Weigert de regio nieuwe
   resources, verhuis dan met `switch-region.ps1` (design §12.4).
3. **App, nog zonder bot.**
   `pwsh ./scripts/deploy-app.ps1 -Environment sandbox -ImageTag <tag> -WhatIf`,
   daarna zonder: de image wordt in Azure gebouwd en de Container App uitgerold.
   `/health/live` geeft `200`; `POST /api/messages` geeft `401`, want er zijn nog
   geen botcredentials.
4. **Bot registreren.** `pwsh ./scripts/register-bot.ps1 -Environment sandbox -Name PolBot`
   maakt met `teams app create --azure` de single-tenant app registration met
   secret, de Azure Bot-resource en de Teams-app, schrijft `botClientId` en
   `teamsAppId` in `sandbox.yaml` en zet de scope, de gegevens en de iconen van de
   app (stap 9). De CLI schrijft het secret naar `.env`: draai tot stap 5 geen
   `uv run pytest` of `uvicorn`.
5. **Secret in de vault.** `pwsh ./scripts/set-bot-secret.ps1 -Environment sandbox`
   zet `CLIENT_SECRET` uit `.env` in Key Vault, drukt alleen het ID af en verwijdert
   `.env`. Noteer de vervaldatum van het secret (twee jaar; in
   `polbot-design/docs/NOTES.md`, N-02).
6. **Bewaar `sandbox.yaml`** met de twee ID's. Het staat niet in Git: zonder het
   bestand registreert een volgende run van `register-bot.ps1` een tweede bot.
7. **App opnieuw uitrollen.** `deploy-app.ps1` met `-WhatIf` en daarna zonder: de
   Container App krijgt `CLIENT_ID` en `TENANT_ID` en verwijst naar
   het secret in de vault, en Bicep neemt de botresource en het Teams-kanaal over.
8. **Controleren.** `teams app doctor <teamsAppId>` meldt `No issues found`.
9. **Gegevens van de app.** `config/teams-app.yaml` bevat ontwikkelaar, korte en
   lange omschrijving, accentkleur en versie; eigen iconen gaan als `color.png`
   (192×192) en `outline.png` (32×32) in `assets/teams-app/`
   (`polbot-design/docs/MANUAL.md`, deel 3). `register-bot.ps1` zet ze bij iedere
   run. Na een wijziging: `version` verhogen, committen, `register-bot.ps1` draaien.
10. **Installeren en vastpinnen.** `teams app get <teamsAppId> --install-link`
    geeft de link. Open hem in de browser waarin je bij
    Teams bent aangemeld, kies Toevoegen, stuur een bericht en zie de echo. Pin de
    app via de drie puntjes in de app-balk. Na een wijziging van de gegevens: de
    app verwijderen en opnieuw toevoegen.
11. **De 15-secondenproef** is gedaan op 27 november 2026; uitkomst
    `turnExecution: background` (`docs/15-second-trial.md`).

## 3. Wat een teardown overleeft

De app registration met haar secret en de Teams-app horen bij de tenant, niet bij
de resourcegroep. Na een teardown is de registratie er nog, maar is de vault
gepurged: maak een nieuw secret en zet het met `set-bot-secret.ps1` in de nieuwe
vault (`polbot-design/docs/NOTES.md`, N-03). De botresource staat in Bicep en komt
met `deploy-app.ps1` terug.
