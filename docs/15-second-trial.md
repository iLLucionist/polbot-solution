---
title: PolBot – de 15-secondenproef
doel: Verslag van de proef die `turnExecution` bepaalt (design §6, keuze 10; §17 stap 0)
datum: 2026-11-27
uitkomst: "turnExecution: background"
---

# De 15-secondenproef

## Vraag

Teams levert een bericht opnieuw af als het HTTP-verzoek niet binnen ongeveer 15
seconden is afgehandeld. Een volledig antwoord van PolBot duurt in het p95 langer.
De vraag uit design §17 ("Wat pas tijdens M0 blijkt"): accepteert Teams een stream
die begint nadat de handler is teruggekeerd, en komt een antwoord van 20 seconden
precies één keer aan?

## Opzet

Variant `background`: de handler start een achtergrondtaak en keert direct terug,
zonder `ctx.stream` aan te raken (de twee regels van §6, keuze 10). De taak doet de
rest. De berichttekst kiest de modus, zodat één uitrol beide modi bedient:

| Bericht | Wat de taak doet |
|---|---|
| `trial` | direct een statusupdate, na 3 s de eerste tekst, daarna drie stukken tekst, en na 20 s het afsluitende bericht |
| `trial silent` | 20 s niets, dan de tekst en het afsluitende bericht |
| iets anders | de echo, zoals voorheen |

Code: `apps/orchestrator/src/polbot/channels/teams/trial.py`, gekozen in
`echo.py`; commit `d76933a`, SDK `microsoft-teams-apps` 2.2.1.

Uitgerold met `deploy-app.ps1` als image `orchestrator:b0e003a`, revisie
`ca-polbot-api-poc-neu-01--<revision>`, één replica. De image is gebouwd uit de werkmap
vóór de commit: de tag is die van eenheid E, de code is die van `d76933a`
(de drie bestanden zijn na de build niet meer gewijzigd).

## Uitkomst (27 november 2026, 1:1-chat)

Beide modi geven precies één antwoord. Teams leverde geen bericht opnieuw af.

| | `trial` | `trial silent` |
|---|---|---|
| Activity | `1795798812074`, 17:00:12 UTC | `1795798907694`, 17:01:48 UTC |
| HTTP-antwoord op `/api/messages` | `200`, 0,4 ms na binnenkomst | `200`, 0,2 ms na binnenkomst |
| Eerste bericht naar Teams | statusupdate na 0,5 s (`201 Created`) | tekst na 20,5 s (`201 Created`) |
| Verdere berichten | vier tekststukken na 3,2, 7,5, 11,7 en 16,0 s, elk `202 Accepted` | – |
| Afsluitend bericht | na 20,3 s, `202 Accepted` | na 20,8 s, `202 Accepted` |
| Logregel van de taak | `final message 1795798812777` | `final message 1795798928455` |
| Opnieuw afgeleverd | nee (logs bekeken tot 27 s erna) | nee (logs bekeken tot 61 s erna) |
| Wat de bouwer zag | het statusbolletje, tekst die stap voor stap groeide, aan het eind één bericht met de vier delen | 20 s niets, daarna één bericht |

In de logs staat per bericht één regel met activity-ID, tenant-ID en `aadObjectId`,
geen berichttekst en geen `Background turn failed`.

## Besluit

`turnExecution: background` blijft de keuze. C01 zet de waarde in
`config/application.yaml` (design §12.1). De variant `inline` (C10) is niet nodig
en blijft uitstelbaar (design §2.1).

## Wat de proef niet toetst

- Meer dan één Teams-client: de proef liep in de client van de bouwer.
- Deduplicatie en één turn per gesprek: die komen in C05 en zijn bij `background`
  ook nodig, voor een herhaling die toch komt.
- Wachten op lopende taken bij afsluiten en `terminationGracePeriodSeconds`
  (§6, keuze 10d): C05. Een uitrol tijdens een lopende turn breekt die nu af.
