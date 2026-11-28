---
title: PolBot – het demoscript van 30 november 2026
doel: Wat de bouwer in de demo van M0-kern vraagt, laat zien en zegt, en wat te doen als iets faalt (M0-C07; design §2.1)
datum: 2026-11-28
uitkomst: "vier demovragen en één klik op een vervolgknop, alle uit het verslag van 28 november"
---

# Het demoscript van maandag 30 november 2026

## Wat de demo laat zien

M0-kern, vanaf het scherm van de bouwer (design §2.1): in Teams desktop, in de
1:1-chat met PolBot, een beleidsvraag stellen en een gestreamd antwoord krijgen met
bronvermelding en een link naar het brondocument. De vragen en wat ze op
28 november 2026 deden, staan in `docs/demo-questions-teams.md`.

PolBot beantwoordt iedere vraag los: de gesprekssessie (`conversationState`, C08) is
er nog niet. Komt die vóór de demo aan, dan geldt dit script niet meer zoals het
staat: loop de vragen dan opnieuw na met die stand.

## Voorbereiding

- **Zondag 29 november:** stel een paar vragen die niet zijn voorbereid. Alles wat
  gemeten is, ging over de dertien eigen vragen.
- **Op de dag zelf:** draai geen `deploy.ps1`. Het script bouwt de index opnieuw en
  vragen falen zolang dat duurt.
- **Een kwartier vooraf:**
  - `/health/ready` geeft 200 (`docs/NOTES.md`, "De Container App bekijken").
  - Stel één vraag in Teams, zodat de eerste demovraag niet de eerste van de dag is.
    Neem er een die niet in het script staat.
  - Houd het Teams-venster breed. In Teams in de browser stond bij 1280 pixels één
    vervolgknop en bij ongeveer 500 pixels geen.
  - Zet Teams in de browser (`teams.cloud.microsoft`), aangemeld, klaar in een
    tweede venster.
- **Zeg bij ieder antwoord** dat de bron leidend is. De voetregel onder het
  antwoord zegt het ook.

## De vragen

Stel de vragen letterlijk zoals ze hier staan; ze komen uit
`evals/quality/demo_questions.yaml`.

### 1. Een antwoord uit twee documenten, met bronlink (vraag 7)

> Ik ben op sabbatical en ben deze week ziek geworden. Volgende maandag zou ik weer
> beginnen, maar dat lukt waarschijnlijk niet. Krijg ik dan loon, en wat moet ik doen?

- Op 28 november: `answered`, met bronnen uit de sabbaticalregeling (artikel 9) en
  de cao (artikel 14), alle drie de kernpunten; compleet na 4,2 s.
- Laat zien: de statusupdate, de tekst die binnenkomt, de nummers `[n]` en het
  AI-label.
- Klik op een nummer: een kaart met de titel, de sectie en het begin van de passage.
- Klik op de bronlink en zeg vooraf dat hij het document downloadt. Teams
  toont het niet zelf; open het bestand uit de map Downloads. Een viewer is een
  wens voor later (N-26).

### 2. Een klik op een vervolgknop

- Klik op de knop onder het antwoord op vraag 7. Teams toont er hoogstens één,
  ook als PolBot er drie voorstelt.
- Zeg: een klik stelt een nieuwe, losse vraag.
- Op 28 november gaven vijf klikken in Teams alle vijf een antwoord met bron. Bij
  de metingen van C04 bleef één van negen vervolgvragen zonder antwoord. Dat kan
  hier ook gebeuren; zeg dan dat dit de eerlijke weigering is.

### 3. Een antwoord dat alleen in een tabel staat (vraag 9)

> De vader van een medewerker is vannacht overleden. Hoeveel dagen bijzonder verlof
> krijgt zij, en mag ze die ook na de uitvaart opnemen?

- Op 28 november: `answered`, met een bron uit de cao (artikel 7.6), alle drie de
  kernpunten; compleet na 3,2 s.
- Zeg: de vijf dagen staan alleen in de tabel van artikel 7.6, niet in de lopende
  tekst.

### 4. De eerlijke weigering (vraag 11)

> Ik ga na mijn bevallingsverlof weer aan het werk. Betaalt de werkgever mee aan de
> kosten van de kinderopvang?

- Op 28 november: `insufficient_information`. Teams toont "De beleidsdocumenten
  geven geen antwoord op deze vraag.", zonder bron en zonder AI-label.
- Zeg: de cao regelt het bevallingsverlof wel, maar noemt nergens kinderopvang.
  PolBot verzint er niets bij.

### Reserve (vraag 4)

> Ik werk hier sinds 1 maart 2025 en wil van 1 april tot en met 31 juli 2028
> onbetaald verlof om met mijn gezin te reizen. Kan dat, en wanneer moet ik het
> aanvragen?

- Op 28 november: `answered`, met bronnen uit de sabbaticalregeling en één uit de
  cao; drie van de vier kernpunten.

## Niet doen

- **Geen vervolgvraag typen die op het vorige antwoord leunt**, zoals "en bij
  deeltijd?". PolBot beantwoordt iedere vraag los. Op 28 november gaf "wat is de
  middelste trede?" na een vraag over schaal 10 de weigering (C05).
- **Niet in een smal venster werken:** dan verdwijnt de vervolgknop.

## Als het misgaat

- **Teams desktop start niet of hangt:** ga verder in Teams in de browser. Daar
  gaven alle dertien vragen op 28 november het verwachte antwoord.
- **Geen statusupdate of geen antwoord:** kijk of `/health/ready` 200 geeft en welke
  revisie het verkeer heeft (`docs/NOTES.md`, "De Container App bekijken"). Stel de
  vraag daarna opnieuw. Een vastgelopen beurt eindigt na hoogstens 90 seconden met
  een foutmelding (`turnTimeoutSeconds`), en daarna is het gesprek weer vrij.
- **De bronlink werkt niet meer:** een leeslink is 24 uur geldig
  (`sourceLinkTtlHours`). Stel de vraag opnieuw; het nieuwe antwoord heeft een
  nieuwe link.
- **Het netwerk valt weg:** probeer de hotspot van een telefoon. Werkt dat niet,
  laat dan het verslag zien (`docs/demo-questions-teams.md`): de uitkomst, de bronnen
  en de tijden van alle dertien vragen. `/v1/chat` lokaal is geen uitweg, want ook
  dat vraagt Search en het model in Azure.
