---
title: PolBot – installatieplan
doel: De kortste route waarlangs iemand PolBot in een eigen tenant uitrolt, met per stap wat er staat en wat nog gebouwd moet worden
bijgewerkt: 2026-11-29
design_version: "0.60"
status: work in progress, nog niet gebruiken
---

# Installatieplan

> **Work in progress. Nog niet gebruiken.** Dit is een eerste concept. De bouwer
> heeft het niet beoordeeld en de keuzes onder "Open vragen" zijn niet gemaakt. We
> kijken er na de POC naar. Volg tot dan `docs/prerequisites.md` en de `README.md`.

Dit is een plan, geen handleiding. Het beschrijft de route die een installatie moet
krijgen en zegt per stap of die vandaag bestaat. De stappen zoals ze nu werken staan
in `docs/prerequisites.md`; de commando's om te bekijken en terug te draaien in
`docs/NOTES.md`; de achtergrond in het design (§12.4, §12.5, §12.6).

Een installatie vanuit een verse clone is nog niet gedaan. De omgeving `sandbox` is
stap voor stap opgebouwd terwijl de code groeide. De schone heruitrol is backlog
M0-F14, de proef in een lege omgeving is M7.

## Uitgangspunten

1. **Eén uitrolpad.** De scripts onder `scripts/` bevatten alle uitrollogica. Een
   laptop en een pipeline draaien hetzelfde script (design §12.4).
2. **Eerst lokaal, dan de pipeline.** De eerste omgeving komt vanaf de laptop, zodat
   er binnen minuten een werkende bot staat. De pipelines komen daarna.
3. **Gedeelde omgevingen via de pipeline.** Een sandbox rolt iemand zelf uit. In test,
   acceptatie en productie rolt alleen de pipeline uit, met een goedkeuring ervoor.
4. **Geen secrets.** De bot meldt zich aan als managed identity: er is geen app
   registration en geen client secret. De pipeline meldt zich aan met workload identity
   federation: Azure DevOps geeft iedere run een kort geldig bewijs van wie hij is,
   en Entra wisselt dat om voor toegang. Er is geen wachtwoord dat kan lekken of
   verlopen.

Punt 1 staat in het design, en van punt 4 de pipeline. Punt 2 en 3 zijn een voorstel.
Over de bot in punt 4 staat hieronder een waarschuwing.

## Aanmelden en rechten, kort uitgelegd

Een programma moet kunnen bewijzen wie het is, net als een mens. Bij PolBot gebeurt
dat op drie plekken: de bot bij Teams, de applicatie bij de diensten van Azure
(zoeken, het taalmodel, opslag) en de pipeline bij Azure. Er zijn drie manieren, van
oud naar nieuw.

| Manier | Hoe het werkt | Nadeel |
|---|---|---|
| Secret | Een wachtwoord voor het programma. Het hoort bij een app registration: de inschrijving van het programma in Entra, de gebruikersadministratie van Microsoft | Iemand moet het veilig bewaren en vóór de vervaldatum vervangen. Wie het in handen krijgt, kan zich als het programma voordoen |
| Federatie | Geen wachtwoord. Entra vertrouwt een ander systeem, zoals Azure of Azure DevOps, dat zegt: dit programma draait bij mij. Het programma krijgt dan een toegangsbewijs dat kort geldig is | De inschrijving in Entra blijft meestal nodig, en dus iemand die haar mag maken |
| Managed identity | Azure maakt en beheert de identiteit zelf, voor één onderdeel dat in Azure draait. Er is niets om te bewaren, te vervangen of te lekken | Werkt alleen voor wat in Azure draait |

Aanmelden is de helft. De andere helft is wat een identiteit mag: dat regelen rollen,
per dienst. De applicatie mag bijvoorbeeld zoeken en auditregels schrijven, en verder
niets. Een sleutel die overal op past, bestaat niet.

Het advies van Microsoft, en van het design: een managed identity waar het kan,
federatie waar een inschrijving in Entra nodig is, en een secret alleen als het niet
anders kan. Voor de bot raadt Microsoft het middelste aan.

**Waarom de bot anders is.** De applicatie en de pipeline kloppen zelf ergens aan en
bewijzen wie ze zijn. Niemand hoeft hen te kunnen vinden. De bot wordt ook
aangesproken: Teams moet weten bij welke bot een bericht hoort, en gebruikt daarvoor
het ID van de bot. Dat ID staat in het pakket van de Teams-app en in ieder bericht dat
Teams aflevert, en moet dus blijven bestaan.

- Een inschrijving in Entra blijft staan, wat er in Azure ook gebeurt.
- Een managed identity is zelf een onderdeel in Azure. Na een teardown of een
  regiowissel is er een nieuwe, met een nieuw ID, en moet iedereen de app in Teams
  opnieuw installeren.
- Moet de medewerker zich later zelf bij de bot kunnen aanmelden (single sign-on), dan
  vraagt dat een inschrijving.

Daarom het advies voor een bot: de inschrijving als vaste naam, en de managed identity
als bewijs dat erbij hoort. Dat is federatie, en ook dan is er geen secret. Microsoft
geeft bij dat advies zelf geen reden; de drie punten volgen uit hoe een bot werkt.

Waar PolBot staat:

- De applicatie bij de diensten van Azure: een managed identity, al sinds de POC.
- De pipeline: federatie. Nog niet gebouwd.
- De bot bij Teams: in de POC een secret, dat in Key Vault staat, de kluis van Azure.
  Dit plan wil daar een managed identity.

**Waarschuwing bij de bot.** Microsoft noemt het bottype met een managed identity
sinds 9 november 2026 legacy. Het raadt voor nieuwe ontwikkeling een app registration
aan met de managed identity als federated credential; dat is route a van ADR-02
(design §18.2) en ook de voorkeur van het design. Dit plan beschrijft toch de route
zonder app registration, omdat ze niets van Entra vraagt, en legt de keuze voor als
open vraag 2. Niets hiervan is gebouwd of beproefd.

## De route

| # | Stap | Hoe | Stand op 29 november 2026 |
|---|---|---|---|
| 1 | Voorwaarden: gereedschap, aanmelden, rechten, modelquotum | `docs/prerequisites.md`, deel 1 | werkt; `bootstrap-subscription.ps1` staat nog in `polbot-design` |
| 2 | Twee clones naast elkaar: `polbot-solution` en de corpusrepository | `git clone` | werkt |
| 3 | De omgevingsconfiguratie aanmaken | `init-environment.ps1 -Environment <env>` | werkt; gebruikt voor `sandbox` |
| 4 | De eerste uitrol, met de bot | `deploy.ps1 -Environment <env>`: de bot is de managed identity van de orchestrator en komt met de uitrol mee | bestaat niet. Nu zes commando's in vaste volgorde, met een app registration en een secret (`docs/prerequisites.md`, deel 2, stap 2 tot 7, daarna `deploy.ps1`); gedaan op 27 november 2026 met de echo-bot, niet herhaald met de huidige code |
| 5 | De app in Teams installeren | één script bouwt het pakket uit de manifesttemplate; daarna uploaden in Teams (Apps → Manage your apps → Upload an app) | het script bestaat niet. Nu maakt `teams app create` de app en open je de installatielink. Het uploaden is met de hand, en dat blijft zo |
| 6 | Eigen documenten met sidecar in de corpusrepository | `publish-sources.ps1`, daarna `build-corpus.ps1` | werkt |
| 7 | Iedere volgende uitrol | `deploy.ps1 -Environment <env>` | werkt; een tweede run verandert niets |
| 8 | De pipelines neerzetten | één script | bestaat niet; de map `pipelines/` is leeg |
| 9 | Een volgende omgeving | stap 3 opnieuw, daarna de pipeline | niet beproefd |

Het doel is dat stap 4 gewoon `deploy.ps1` is en dat stap 5 en stap 8 elk één commando
zijn. Dan is een installatie: voorwaarden, twee clones, vier commando's en één upload
in Teams.

## Wat met de hand blijft

Deze stappen liggen buiten de resourcegroep en vragen rechten op de tenant of op de
organisatie in Azure DevOps (design §12.5).

- Het modelquotum aanvragen. Dat kan dagen duren.
- In Teams het uploaden van eigen apps toestaan, en het pakket van de app uploaden.
- De organisatie in Azure DevOps aanmaken en aan een subscription koppelen voor de
  facturering.
- Azure Pipelines toegang geven tot de repositories op GitHub.
- Het omgevingsbestand als Secure File uploaden (design §12.4). Een Secure File is
  niet te vervangen: na een wijziging gaat het oude weg en het nieuwe erin.
- Voor de pilot: de app in de appcatalogus van de organisatie zetten.

Met de route van dit plan is voor de bot in Entra niets nodig: geen app registration,
geen secret en geen rol. Met de route die Microsoft aanraadt is er één app registration
nodig, en dus iemand die haar mag maken (open vraag 2).

## Wat nog gebouwd moet worden

| Wat | Waar het al staat | Nieuw in dit plan |
|---|---|---|
| `bootstrap-subscription.ps1` in deze repository | `polbot-design/docs/NOTES.md`, N-05; backlog M0-F14 | nee |
| Teardown en een schone heruitrol uit twee clones | backlog M0-F14; design §12.6 | nee |
| De vier pipelines op één template | backlog M0-P03; design §12.4 | nee |
| De service connection met federatie en de rollen | backlog M0-P02; design §12.5, punt 7 | dat een script het doet |
| De pipelines en de environments aanmaken in Azure DevOps | `bootstrap-tenant.ps1`, vanaf M1 (design §12.5) | dat het bij M0-pipeline hoort, niet bij M1 |
| De bot als managed identity: `bot.bicep`, `app.bicep` en de startcontrole (stap 4). `register-bot.ps1` en `set-bot-secret.ps1` vervallen | design §18.2, ADR-02, route b: genoemd, niet de voorkeur | ja |
| Eén script dat het pakket van de Teams-app bouwt uit een manifesttemplate (stap 5) | design §4.1: de template vanaf M0-afronding | dat het bij de eerste uitrol hoort |
| Meer omgevingen, met een goedkeuring per omgeving | M1 (design §17) | de regel van uitgangspunt 3 |

## De bot zonder app registration: wat is nagelezen

Nagelezen op 29 november 2026 op Microsoft Learn en in de broncode van de Teams SDK
(2.2.1) en de Teams Developer CLI (3.1.0). Niets hiervan is gebouwd of beproefd. Een
proef in de sandbox is op 29 november 2026 overwogen en vervallen.

| Vraag | Antwoord |
|---|---|
| Kan Azure Bot Service het? | Ja: het bottype `UserAssignedMSI`, met het Teams-kanaal. Het bot-ID is de client-ID van de identiteit |
| Wat heeft de SDK nodig? | `CLIENT_ID` op de client-ID van de identiteit, `TENANT_ID` en geen `CLIENT_SECRET`. Het kan de identiteit van de orchestrator zijn |
| Hoe ontstaat de Teams-app? | Niet met de CLI: `teams app create` maakt altijd een app registration aan, ook met `--no-secret`. Het pakket komt uit een manifesttemplate in Git en wordt in Teams geüpload |
| Welke rechten vraagt het? | In Entra geen. In Azure Owner op de resourcegroep, zoals nu. In Teams het uploaden van eigen apps |

Twee dingen wegen ertegen. Het label legacy uit de waarschuwing hierboven; het staat
op Learn, "Choose an Agent Communication Service registration type". En het bot-ID
hangt aan de identiteit: na een teardown of een regiowissel is er een nieuw bot-ID en
moet de app in Teams opnieuw worden geïnstalleerd.

## Azure DevOps: wat een script kan

Nagelezen op Microsoft Learn op 29 november 2026. Niets hiervan is gebouwd of
beproefd.

| Stap | Met de CLI |
|---|---|
| Een pipeline aanmaken uit een YAML-bestand in een repository op GitHub | `az pipelines create --repository <owner>/<repo> --repository-type github --yml-path <pad> --service-connection <id> --skip-first-run` |
| De verbinding met GitHub | `az devops service-endpoint github create` |
| De service connection naar Azure, met federatie | geen eigen commando: `az devops service-endpoint azurerm create` kent alleen een secret of een certificaat. Wel met `az devops service-endpoint create --service-endpoint-configuration <bestand>` of met de REST API |
| Een pipeline toestaan een verbinding te gebruiken | `az devops service-endpoint update --id <id> --enable-for-all`; Microsoft raadt aan dit per pipeline te doen |
| Environments, met hun goedkeuringen | geen CLI-commando; de REST API of de webinterface |

De federatie zelf bestaat uit twee helften. In Entra krijgt de identiteit van de
pipeline een federated credential met een uitgever en een onderwerp. In Azure DevOps
verwijst de service connection naar die identiteit. Het onderwerp heeft de vorm
`sc://<organisatie>/<project>/<naam van de service connection>`. Nieuwe verbindingen
gebruiken de uitgever `https://login.microsoftonline.com/`; de oude uitgever van
Azure DevOps vervalt op 1 juli 2027.

De service connection met federatie is het onzekere deel: Microsoft beschrijft de
route door de portal en noemt de REST API in één zin. Dat vraagt een proef vóór er
een script op wordt gebouwd.

## Open vragen

1. Uitgangspunt 2 en 3, de bot als managed identity en de vier regels "nieuw in dit
   plan" staan niet in het design. Het design gaat voor: ze vragen een designversie
   voordat er iets van wordt gebouwd.
2. De bot als managed identity, of met een app registration zonder secret? Het eerste
   vraagt niets van Entra, maar Microsoft noemt het legacy. Het tweede vraagt één app
   registration en is wat Microsoft aanraadt en wat het design nu verkiest (ADR-02).
   Geen van beide is beproefd.
3. Alleen als de bot een app registration houdt: hoort het script voor de eerste uitrol
   naast `deploy.ps1`, of wordt het een deel van `bootstrap-tenant.ps1`? Het registreert
   een bot, en dat mag maar één keer per omgeving gebeuren.
4. Alleen als de bot een app registration houdt: start de huidige image in Azure zolang
   de bot niet is geregistreerd? Stap 3 van `docs/prerequisites.md` is alleen met de
   echo-bot gedaan.
5. De verbinding met GitHub: het design noemt de GitHub App van Azure Pipelines
   (backlog M0-P01). De CLI maakt een verbinding met een token. Welke van de twee?
6. Krijgt iedere omgeving een eigen identiteit voor de pipeline, of één identiteit
   met rollen per resourcegroep?
7. Waar komt dit plan terecht als het is gebouwd: wordt het de handleiding, of gaat
   de inhoud naar `docs/prerequisites.md` en de `README.md`?
