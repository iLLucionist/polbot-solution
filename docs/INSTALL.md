---
title: PolBot – installatieplan
doel: De kortste route waarlangs iemand PolBot in een eigen tenant uitrolt, met per stap wat er staat en wat nog gebouwd moet worden
bijgewerkt: 2026-11-29
design_version: "0.57"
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
4. **Geen secret buiten Key Vault.** De pipeline meldt zich aan met workload identity
   federation: Azure DevOps geeft iedere run een kort geldig bewijs van wie hij is,
   en Entra wisselt dat om voor toegang. Er is geen wachtwoord dat kan lekken of
   verlopen.

Punt 1 en 4 staan in het design. Punt 2 en 3 zijn een voorstel (zie "Open vragen").

## De route

| # | Stap | Hoe | Stand op 29 november 2026 |
|---|---|---|---|
| 1 | Voorwaarden: gereedschap, aanmelden, rechten, modelquotum | `docs/prerequisites.md`, deel 1 | werkt; `bootstrap-subscription.ps1` staat nog in `polbot-design` |
| 2 | Twee clones naast elkaar: `polbot-solution` en de corpusrepository | `git clone` | werkt |
| 3 | De omgevingsconfiguratie aanmaken | `init-environment.ps1 -Environment <env>` | werkt; gebruikt voor `sandbox` |
| 4 | De eerste uitrol, met de bot | nu zes commando's in vaste volgorde (`docs/prerequisites.md`, deel 2, stap 2 tot 7, daarna `deploy.ps1`) | gedaan op 27 november 2026 met de echo-bot; niet herhaald met de huidige code |
| 5 | De app in Teams installeren | de installatielink openen en Toevoegen kiezen | met de hand, en dat blijft zo |
| 6 | Eigen documenten met sidecar in de corpusrepository | `publish-sources.ps1`, daarna `build-corpus.ps1` | werkt |
| 7 | Iedere volgende uitrol | `deploy.ps1 -Environment <env>` | werkt; een tweede run verandert niets |
| 8 | De pipelines neerzetten | één script | bestaat niet; de map `pipelines/` is leeg |
| 9 | Een volgende omgeving | stap 3 opnieuw, daarna de pipeline | niet beproefd |

Het doel is dat stap 4 en stap 8 elk één commando zijn. Dan is een installatie:
voorwaarden, twee clones, drie commando's en één klik in Teams.

## Wat met de hand blijft

Deze stappen liggen buiten de resourcegroep en vragen rechten op de tenant of op de
organisatie in Azure DevOps (design §12.5).

- Het modelquotum aanvragen. Dat kan dagen duren.
- In Teams het uploaden van eigen apps toestaan, en de app toevoegen.
- De organisatie in Azure DevOps aanmaken en aan een subscription koppelen voor de
  facturering.
- Azure Pipelines toegang geven tot de repositories op GitHub.
- Het omgevingsbestand als Secure File uploaden (design §12.4). Een Secure File is
  niet te vervangen: na een wijziging gaat het oude weg en het nieuwe erin.
- Voor de pilot: de app in de appcatalogus van de organisatie zetten.

## Wat nog gebouwd moet worden

| Wat | Waar het al staat | Nieuw in dit plan |
|---|---|---|
| `bootstrap-subscription.ps1` in deze repository | `polbot-design/docs/NOTES.md`, N-05; backlog M0-F14 | nee |
| Teardown en een schone heruitrol uit twee clones | backlog M0-F14; design §12.6 | nee |
| De vier pipelines op één template | backlog M0-P03; design §12.4 | nee |
| De service connection met federatie en de rollen | backlog M0-P02; design §12.5, punt 7 | dat een script het doet |
| De pipelines en de environments aanmaken in Azure DevOps | `bootstrap-tenant.ps1`, vanaf M1 (design §12.5) | dat het bij M0-pipeline hoort, niet bij M1 |
| Eén script voor de eerste uitrol (stap 4) | nergens | ja |
| Meer omgevingen, met een goedkeuring per omgeving | M1 (design §17) | de regel van uitgangspunt 3 |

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

1. Uitgangspunt 2 en 3 en de drie regels "nieuw in dit plan" staan niet in het
   design. Het design gaat voor: ze vragen een designversie voordat er iets van wordt
   gebouwd.
2. Hoort het script voor de eerste uitrol naast `deploy.ps1`, of wordt het een deel
   van `bootstrap-tenant.ps1`? Het registreert een bot, en dat mag maar één keer per
   omgeving gebeuren.
3. Start de huidige image in Azure zolang de bot niet is geregistreerd? Stap 3 van
   `docs/prerequisites.md` is alleen met de echo-bot gedaan.
4. De verbinding met GitHub: het design noemt de GitHub App van Azure Pipelines
   (backlog M0-P01). De CLI maakt een verbinding met een token. Welke van de twee?
5. Krijgt iedere omgeving een eigen identiteit voor de pipeline, of één identiteit
   met rollen per resourcegroep?
6. Waar komt dit plan terecht als het is gebouwd: wordt het de handleiding, of gaat
   de inhoud naar `docs/prerequisites.md` en de `README.md`?
