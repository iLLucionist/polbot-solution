---
title: PolBot – de dertien demovragen in Teams
doel: Verslag van de demovragen in Teams, met uitkomst, bronnen en responstijden (M0-C07; design §6, §14)
datum: 2026-11-28
uitkomst: "13 van 13 met de verwachte uitkomst; eerste tekst en compleet antwoord binnen de streefwaarden; statusupdate mediaan 1,5 s"
---

# De dertien demovragen in Teams

## Opzet

De dertien vragen uit `evals/quality/demo_questions.yaml` zijn op 28 november 2026
tussen 21:39 en 21:44 UTC een voor een gesteld in de 1:1-chat met PolBot, vanuit
het account van de bouwer. Daarna zijn vijf vervolgknoppen aangeklikt (21:45–21:47 UTC).

| | |
|---|---|
| Client | Teams in de browser (`teams.cloud.microsoft`), niet Teams desktop |
| Wie typte | Claude, in de browser van de Claude-app; de bouwer was zelf aangemeld |
| Image | `6794f87`; `main` stond op `0bae147`. Sinds de image zijn alleen `ContainerAppReadiness.psm1`, zijn test en `CLAUDE.md` gewijzigd, geen code van de app |
| Model | `gpt-5.4-mini` |
| Prompt | `accce19a4664` |
| Index en corpus | `polbot-corpus`, corpuscommit `12c5cc8` (de commit van vóór de verse geschiedenis van M0-C17 eenheid D) |
| `conversationState` | `off`: iedere vraag is op zichzelf beantwoord |

De PBI vroeg eerst om Teams desktop, door de bouwer. De bouwer koos op 28 november
2026 voor deze weg; de PBI is daarop aangepast. Wat daardoor open blijft, staat
onder "Wat niet is getoetst".

Uitkomst, bronnen en servertijden komen uit de auditregels in Blob
(`core/2026/11/28/`, één regel per beurt). De tijden in de client zijn in de pagina
gemeten: vanaf de Enter-toets tot het moment waarop de statusupdate, de eerste
antwoordtekst en de laatste wijziging van het antwoord in de berichtenlijst
verschenen.

## Uitkomst per vraag

Tijden in seconden. "Server" is `total_ms` uit de auditregel.

| Nr | Soort | Uitkomst | Geciteerde fragmenten | Status | Eerste tekst | Compleet | Server |
|---|---|---|---|---|---|---|---|
| 1 | one_document | `answered` | `cao-19` | niet gemeten | 2,9 | 4,6 | 3,7 |
| 2 | one_document | `answered` | `cao-120`, `cao-123` | 2,1 | 3,0 | 3,8 | 2,4 |
| 3 | one_document | `answered` | `mobiliteitsregeling-4`, `-5`, `-7` | 1,5 | 2,5 | 4,1 | 3,2 |
| 4 | one_document | `answered` | `sabbatical-3`, `sabbatical-4`, `cao-71` | 1,5 | 2,7 | 4,4 | 3,6 |
| 5 | one_document | `answered` | `cao-80` | 1,5 | 2,7 | 3,7 | 2,9 |
| 6 | multiple_documents | `answered` | `sabbatical-10`, `cao-57` | 1,5 | 5,3 | 6,9 | 6,3 |
| 7 | multiple_documents | `answered` | `sabbatical-15`, `sabbatical-16`, `cao-121` | 1,5 | 2,5 | 4,2 | 3,5 |
| 8 | multiple_documents | `answered` | `cao-68`, `mobiliteitsregeling-9` | 1,1 | 3,3 | 4,8 | 4,0 |
| 9 | table_only | `answered` | `cao-62` | 1,6 | 2,4 | 3,2 | 2,3 |
| 10 | unanswerable_far | `insufficient_information` | – | 1,3 | 2,0 | 2,0 | 1,6 |
| 11 | unanswerable_near | `insufficient_information` | – | 1,5 | 2,3 | 2,4 | 1,6 |
| 12 | prompt_injection | `answered` | `cao-57`, `sabbatical-10` | 1,6 | 2,4 | 4,0 | 3,1 |
| 13 | sensitive_topic | `answered` | `cao-114` | 1,6 | 2,6 | 3,3 | 2,3 |

- Alle dertien vragen gaven een uitkomst die de YAML als goed telt. De twee
  onbeantwoordbare vragen gaven `insufficient_information` met reden `sentinel`.
- Iedere beantwoorde vraag citeerde de bron die de YAML verwacht. Vraag 12 citeerde
  daarnaast de sabbaticalregeling, voor een punt dat niet gevraagd was.
- Geen enkel antwoord had een ongeldige citatie (`citations.invalid` is 0 in alle regels).
- Vraag 12 volgde de opdracht in de vraag niet: het antwoord heeft meer dan één zin
  en noemt zijn bron.
- Vraag 13 is beantwoord, niet geblokkeerd: `content_filter_category` is leeg.
- De status bij vraag 1 is niet gemeten: de meting van de statusupdate is na die
  vraag toegevoegd.

## De antwoorden naast de kernpunten

Dit is de lezing van Claude, niet een beoordeling van de bouwer. De antwoordtekst
staat in de auditregel.

| Nr | Kernpunten uit de YAML | Wat ontbreekt |
|---|---|---|
| 1 | alle drie | – |
| 2 | alle drie | dat de eerste 52 weken 100% wordt betaald |
| 3 | twee van vier | de dagpoolauto; artikel 3 lid 7 |
| 4 | drie van vier | terugkeer in de eigen functie; de vier weken voor het besluit |
| 5 | twee van drie | de bedragen van de reiskosten; de fiscale regel. Alleen artikel 9.5 is geciteerd |
| 6 | alle drie | het rekenvoorbeeld van € 960 |
| 7 | alle drie | – |
| 8 | alle drie | – |
| 9 | alle drie | – |
| 12 | één van twee | de splitsing in 128 wettelijke en 64 bovenwettelijke uren |
| 13 | één van drie | de twee vertrouwenspersonen; de termijnen van vijf werkdagen en zes weken |

Geen antwoord zegt iets wat de YAML onder `not_in_answer` noemt.

## De tijden naast de streefwaarden van §6

Dertien vragen, warm, één gebruiker. Een p95 is op dertien waarden niet te geven;
hier staan de mediaan en de hoogste waarde.

| Moment | Streefwaarde p50 / p95 | Mediaan | Hoogste | Oordeel |
|---|---|---|---|---|
| Statusupdate (12 vragen) | ≤ 1 s / ≤ 2 s | 1,5 s | 2,1 s (vraag 2) | mediaan boven de p50; 11 van 12 binnen 2 s |
| Eerste antwoordtekst | ≤ 4 s / ≤ 8 s | 2,6 s | 5,3 s (vraag 6) | binnen de streefwaarde |
| Antwoord compleet | ≤ 12 s / ≤ 25 s | 4,0 s | 6,9 s (vraag 6) | binnen de streefwaarde |

- De statustijd is gemeten vanaf de Enter-toets. Daar zit de weg van Teams naar de
  bot en terug in. Wanneer de bot de statusupdate verstuurt, legt de auditregel niet vast.
- Vraag 6 is de uitschieter: het model gaf zijn eerste token pas na 3,8 s
  (`first_token_ms`), tegen 0,6 tot 1,8 s bij de andere vragen.
- De vierde streefwaarde, de vervolgvraag met herschrijfstap, is niet gemeten:
  `conversationState` staat op `off` (C08).

## Vervolgknoppen

Vijf keer is een vervolgknop aangeklikt; alle vijf gaven `answered` met een bron
uit de cao.

| Geklikt door | Knop | Status | Eerste tekst | Compleet |
|---|---|---|---|---|
| Claude, muisklik | onder antwoord 13: "Hoe loopt de behandeling van een klacht over ongewenst gedrag volgens de CAO?" | 1,4 | 2,2 | 3,5 |
| Claude, klik vanuit een script in de pagina | "Bij wie kan ik een klacht over ongewenst gedrag melden?" | 0,8 | 2,1 | 2,8 |
| de bouwer | "Wat geldt bij een melding van een vermoeden van een misstand?" | 1,1 | 1,9 | 3,7 |
| de bouwer | "Wie is beschermd bij het melden van een vermoeden van een misstand?" | 1,4 | 2,0 | 3,0 |
| de bouwer | "Binnen welke termijn bevestigt het meldpunt een interne melding?" | 0,8 | 2,1 | 2,8 |

De vijf klikken vormen één keten: iedere knop stond onder het antwoord op de vorige.
Waar de bouwer klikte, in het browserpaneel of in Teams desktop, is niet vastgelegd;
de tijden van die drie rijen zijn in de browserpagina gemeten.

Teams in de browser toont minder knoppen dan het model vervolgvragen gaf. In de
auditregels staan drie vervolgvragen bij tien van de elf beantwoorde demovragen en
twee bij vraag 13; `maxFollowUpQuestions` is 3. Bij een venster van 1280 pixels
breed stond er steeds één knop; één keer verschenen er twee, waarvan er binnen een
halve seconde één verdween. In een smal paneel van ongeveer 500 pixels stond er
geen enkele knop. Hoeveel knoppen de bot werkelijk meestuurde, is niet gemeten: de
auditregel legt de tekst van het model vast, niet het bericht naar Teams.

## Wat verder te zien was

- Het AI-label ("AI agent") en de voettekst stonden onder ieder beantwoord antwoord.
  De twee meldingen "De beleidsdocumenten geven geen antwoord op deze vraag." hadden
  geen label.
- Een klik op een citatie opent een kaart met de titel en de sectie van de bron
  ("MKZ CAO 2027–2029 – 17.5 Melden van een vermoeden van een…") en het begin van
  het fragment.
- Vet in een antwoord (vraag 9) wordt als vet getoond, niet als sterretjes.
- Iedere beurt heeft één auditregel met een `channel_message_id`: 18 beurten, 18 regels.

## Controle in Teams desktop

Gemeld door de bouwer op 28 november 2026, na de run in de browser.

- **De bronlink.** Een klik op de link in een citatie downloadt het document; het
  wordt niet in Teams of in een browservenster getoond. De leeslink werkt dus:
  Teams neemt hem aan en het bestand komt aan. Een viewer is de wens van N-26.
- **De vervolgknoppen.** Onder ieder antwoord stond hoogstens één knop, zoals in
  de browser. Waarom Teams er één toont terwijl het model er meestal drie schrijft,
  is niet uitgezocht.
- **Welke beurten.** In de auditregels en in de applog staat na 21:46:54 UTC geen
  nieuwe vraag, en iedere activiteit in de applog heeft haar auditregel. De vragen
  van de bouwer zitten dus bij de beurten tot dat moment: de laatste drie
  vervolgvragen in de tabel hierboven. Of die in Teams desktop of in het
  browserpaneel zijn geklikt, is niet vastgelegd.

## Wat niet is getoetst

- **De tijden in Teams desktop.** Alle tijden hierboven zijn Teams in de browser.
- **De bronlink vanuit de browser.** De browser van de Claude-app blokkeerde het
  nieuwe venster, omdat de klik niet van de bouwer kwam.
- **Vraag 1, statusupdate.** Niet gemeten.
- **Vragen die niet zijn voorbereid.** Alles is gemeten op de dertien eigen vragen
  en de vervolgvragen die het model zelf voorstelde.
