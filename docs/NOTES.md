---
title: PolBot solution – notities van de bouwer
doel: Commando's om te bouwen, uit te rollen en te beheren, om op te zoeken
bijgewerkt: 2026-11-29
---

# Notities bij de implementatie

Commando's ter referentie, voor de omgeving `sandbox` in North Europe. Ze horen bij
de implementatie; uitzonderingen op het design en open besluiten staan in
`polbot-design/docs/NOTES.md`. Werk dit bestand bij als een script, een resource of
een naam verandert.

De namen komen uit `config/naming.yaml`: per resourcetype de afkorting, wel of geen
scheidingsteken en wel of geen suffix (design §12.2). Een andere vorm is een andere naam
en dus een nieuwe resource naast de oude: kies de vorm vóór de eerste uitrol van een type.
De actuele namen staan in `config/environments/sandbox.yaml` en in de outputs van de
uitrol. Draai alles vanuit `~/Projects/polbot-solution`.

`config/environments/sandbox.yaml` is lokaal en staat niet in Git (design §12.4): het bevat de
waarden van de tenant. Git heeft `config/environments/example.yaml`, met dezelfde sleutels en
plaatshouders. Een verse clone heeft het bestand niet, en zonder het bestand compileren
`foundation.bicep` en `app.bicep` niet. Een nieuwe omgeving maak je met
`pwsh ./scripts/init-environment.ps1 -Environment sandbox`. Een bestaande omgeving neem je over door
haar bestand te kopiëren, niet door de registratie opnieuw te draaien: `register-bot.ps1` registreert
een tweede bot zolang `botClientId` leeg is, en een nieuw bestand van `init-environment.ps1` heeft het leeg.

Het bestand van de hoofdcheckout is het enige waarin scripts schrijven: draai `init-environment.ps1`,
`register-bot.ps1` en `switch-region.ps1` daar. Elke andere plek heeft een kopie die niet wordt bijgehouden;
maak haar opnieuw na een wijziging.
- Een worktree die Claude Code aanmaakt, krijgt de kopie vanzelf, door de regel in `.worktreeinclude`.
- Een worktree die je met de hand maakt (`git worktree add`): vanuit de root van die worktree, in `pwsh`,
  `$main = Split-Path (git rev-parse --path-format=absolute --git-common-dir)`, dan
  `Copy-Item "$main/config/environments/sandbox.yaml" config/environments/` en `Copy-Item "$main/docs/NOTES_PRIVATE.md" docs/`.
- Alleen compileren, zonder omgeving: kopieer `config/environments/example.yaml` naar
  `config/environments/sandbox.yaml`. Uitrollen kan daarmee niet.

`docs/NOTES_PRIVATE.md` is lokaal en staat niet in Git (design §8): daar staat wat deze ene omgeving
heeft en niet in een openbaar bestand hoort, zoals een volledig adres of een berekend achtervoegsel. Het
mag leeg zijn: de commando's hieronder lezen zulke waarden uit de outputs van de uitrol. Het staat in de
hoofdcheckout; een worktree krijgt een kopie via `.worktreeinclude`, of met het commando hierboven.

`switch-region.ps1` weigert te starten zolang de resourcegroep een Container App bevat:
het verhuist alleen een foundation. De hele omgeving verhuizen komt met C16.

## Eenmalig per terminal
- `az account set --subscription <subscriptionId uit config/environments/sandbox.yaml>`:
  de commando's hieronder geven geen `--subscription` mee.

## Lokaal: de code (seconden, geen Docker)
- `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run pyright`.
  `uv run pytest -m integration` draait alleen de tests tegen de echte sandbox (niet standaard). Sinds C04
  eenheid E (`tests/integration/`): Search met en zonder geldige entitlement, één gestreamde modelaanroep (de enige
  die geld kost, een fractie van een cent), en een leeslink naar een bron, met en zonder handtekening. Vooraf
  `az login` en `.local/outputs.sandbox.json`; de tests zetten zelf `ENVIRONMENT=sandbox`.
  Sinds C08 eenheid A ook `tests/integration/test_rewrite.py`: de herschrijfaanroep vijf keer per vraagpaar uit
  `evals/quality/demo_questions.yaml`, voor `follow_up_pairs` (gebruikt bij het schrijven van de prompt, 60 aanroepen)
  en voor `test_pairs` (geschreven nadat de prompt vastlag, 30 aanroepen). Per vraag zoekt hij ook in de index: staat
  een verwachte bron in de top-k, voor de herschreven vraag, de vervolgvraag zoals gesteld en de opgeschreven vraag.
  Eén lijst: `uv run pytest -m integration -k "rewrite and test_pairs"`. Per lijst schrijft hij de velden van het
  model, de duur, de tokens en de zoekuitkomst naar `.local/rewrite-runs/<tijd>-<lijst>.json`.
  Sinds C08 eenheid C ook `tests/integration/test_conversation.py`: de vraagparen door `/v1/chat` van de app, in het
  testproces, met `CONVERSATION_STATE=memory` en één `conversation_id` per paar; ongeveer zestig modelaanroepen.
  `uv run pytest -m integration tests/integration/test_conversation.py`. Per lijst schrijft hij iedere beurt (vraag,
  herschreven vraag, tijden, outcome, antwoord, bronnen) naar `.local/conversation-runs/<tijd>-<lijst>.json`.
  Sinds eenheid C2 is dat de meting van design §17: drie rondes van `follow_up_pairs`, `test_pairs` en `check_pairs`,
  de dertien demovragen achter elkaar in één gesprek per ronde (`demo_conversation`) en één ronde met de eerste
  aangeboden vervolgvraag van de eerste zes demovragen (`clicks`); ongeveer 250 beurten, een kwartier. Per beurt ook
  de ronde, de JSON-velden van iedere herschrijfaanroep, hoe de vraag verderging (`went_on`) en of een verwachte
  sectie is geciteerd. Sinds eenheid C3 noemt het runbestand ook de versie van `prompts/conversation-context.md`
  (`conversation_prompt_version`).
- De herschrijfaanroep (sinds C08 eenheid A; design §5.5): `rewriteReasoningEffort` in `config/application.yaml`; de
  deployment is `rewriteDeploymentName` per omgeving en zonder die waarde `chatDeploymentName`. `rewriteModel` leest
  nog niemand. De uitvoergrens is `maxOutputTokens`. Het model antwoordt in JSON (Structured Outputs); is de vraag
  zonder het gesprek te begrijpen, dan geeft de code haar letterlijk terug.
- De gesprekssessie (sinds C08 eenheid B; design §5.5): `conversationState` (`"off"` of `memory`, met aanhalingstekens
  zoals `httpChatMode`; startwaarde `"off"`, sinds eenheid D `memory` voor de proef in Teams), `sessionTimeoutMinutes`
  (15) en `conversationStateTurns` (6) in `config/application.yaml`. Een andere waarde van `conversationState` laat de
  start mislukken. Lokaal uitzetten zonder het bestand te wijzigen: `CONVERSATION_STATE=off`. Sinds eenheid C leest
  `ChatService` de sessie na de statusupdate, herschrijft een vraag als de sessie al beurten heeft, en schrijft de
  sessie na de auditregel terug;
  alleen als het verzoek een `conversation_id` van het kanaal heeft (bij `/v1/chat`: het veld `conversation_id`).
  Is de sessie verlopen, dan staat `userTexts.newConversation` boven de voetregel of de melding. Met `"off"` maakt
  `main.py` geen store en verandert er niets aan een beurt. Sinds eenheid C2: een vraag die gelijk is aan een
  vervolgvraag die PolBot in de sessie aanbood, gaat zonder herschrijfaanroep verder; een vraag die al ieder woord
  van het onderwerp noemt dat het model geeft, gaat verder zoals gesteld; en wijkt de herschreven vraag af van de
  gestelde, dan stuurt `ChatService` vóór het antwoord de regel `userTexts.questionAsRead` met die vraag.
  Sinds eenheid C3 is de herschreven vraag alleen de zoekvraag: het antwoordmodel krijgt de fragmenten, de eerdere
  beurten van de sessie tussen `<conversation>` en `</conversation>`, en de vraag zoals gesteld, met achter de
  instructie de regels van `prompts/conversation-context.md`. Zonder beurten (met `"off"`, bij de eerste vraag van
  een sessie en na het verlopen ervan) is de prompt die van een losse vraag. De sessie bewaart de vraag zoals
  gesteld en het antwoord zonder bronnummers; `userTexts.questionAsRead` is "Ik zoek op:". Sinds eenheid D volgt het
  welkomstbericht de stand: `userTexts.welcome` bij `"off"`, `userTexts.welcomeWithSession` bij `memory`. Die tekst en
  `userTexts.newConversation` noemen de 15 minuten in woorden: verandert `sessionTimeoutMinutes`, dan veranderen zij mee.
- Bicep: `az bicep build --file infra/foundation.bicep` en `az bicep lint --file infra/foundation.bicep`, net zo voor
  `infra/app.bicep` en de modules; de linterregels staan in `infra/bicepconfig.json`. Een parameterbestand:
  `IMAGE_TAG=<tag> az bicep build-params --file infra/environments/sandbox.app.bicepparam --stdout`.
- PowerShell: `pwsh -c 'Invoke-ScriptAnalyzer -Path scripts -Recurse -Settings ./PSScriptAnalyzerSettings.psd1'`, en
  hetzelfde met `-Path tests/scripts` (`-Path` neemt één pad); geen uitvoer is schoon.
  Tests: `pwsh -c 'Invoke-Pester -Path tests/scripts'`; één bestand: `-Path tests/scripts/WhatIf.Tests.ps1`.
- De basis van de scripts is `scripts/lib/PolBot.psd1`, met daarachter één module per onderwerp (sinds C01 eenheid A3):
  generiek `Cli`, `ScriptError`, `WhatIf`, `KeyVault`, `DotEnv`, `Git`, `ContainerImage`, `Readiness` (sinds C02),
  `ContainerAppReadiness` (sinds C05 eenheid C); specifiek `Config`,
  `EnvironmentFile`, `Deployment`, `LocalOutput`, `Assignments`, `TeamsApp`, `Corpus` (sinds C03). `uv` roept alleen `Invoke-Uv` aan
  (in `Cli`), vanuit de root van de repository. Welke functies er zijn:
  `pwsh -c 'Import-Module ./scripts/lib/PolBot.psd1; Get-Command -Module PolBot'`. Een nieuwe functie hoort ook in
  `FunctionsToExport` van het manifest.
- Valkuil: een script met `#Requires -Modules ...` eindigt onder `pwsh -File` (7.7) met exitcode 0, ook na `exit 1`.
  De scripts hebben die regel daarom niet; het manifest eist `powershell-yaml`.
- `ENVIRONMENT=sandbox uv run uvicorn polbot.main:create_app_from_environment --factory --port 8000`
  start de app; `curl -s localhost:8000/health/live` geeft `{"status":"ok"}`. Het settings-object (sinds C04
  eenheid A) leest `config/application.yaml` en de prompts in `prompts/`: `grounded-answer.md` (sinds C04 eenheid C),
  `rewrite-question.md` (sinds C08 eenheid A) en `conversation-context.md` (sinds C08 eenheid C3), met
  `ENVIRONMENT` ook `.local/outputs.<env>.json`, en daarna de
  omgevingsvariabelen, die beide overschrijven (`HTTP_CHAT_MODE=dev`, `ALLOWED_CHANNELS='["teams_personal","http"]'`;
  een lijst als JSON). Zonder `ENVIRONMENT` of zonder outputs-bestand weigert de app te starten en noemt hij de
  ontbrekende velden. Bij het starten logt hij het aantal ID's op de allowlist; nul geeft een waarschuwing.
- Logniveau (sinds C06 eenheid B; design §16.1): `logLevel` in `config/application.yaml` (`INFO`); lokaal overschrijft
  `LOG_LEVEL=DEBUG` het. De Teams SDK logt op DEBUG de hele activity, met vraagtekst: in een Container App blijft hij op
  INFO, wat `logLevel` ook zegt. De request-regels van de Azure SDK en van `httpx2` (de HTTP-client van de OpenAI- en de
  Teams SDK) staan altijd op WARNING. Per geslaagde auditregel in Blob logt de app `audit written: turn <id> in <n> ms`.
- Tijdslimieten en welkomsttekst (sinds C05 eenheid B), in `config/application.yaml`: `turnTimeoutSeconds` (90) per turn,
  `finalMessageTimeoutSeconds` (45) voor het afsluitende bericht, en `userTexts.welcome`, de tekst die PolBot één keer
  stuurt als de app wordt geïnstalleerd (met `conversationState: memory` is dat `userTexts.welcomeWithSession`). Een andere waarde gaat met `deploy-app.ps1` mee in de image. Met de twee limieten
  verandert ook de grace period van de Container App: `app.bicep` rekent haar uit.
- `/v1/chat` in de dev-stand (sinds C04 eenheid F; design §5.2): start de app met
  `ENVIRONMENT=sandbox HTTP_CHAT_MODE=dev ALLOWED_CHANNELS='["teams_personal","http"]' uv run uvicorn polbot.main:create_app_from_environment --factory --port 8000`.
  Vooraf `az login`. Een vraag: `curl -s -X POST localhost:8000/v1/chat -H 'content-type: application/json' -d '{"question": "Hoe lang duurt de proeftijd?"}'`;
  optioneel `"conversation_id"`. Iedere outcome geeft HTTP 200, met `answer`, `citations`, `follow_up_questions`, `outcome`, `outcome_reason` en `turn_id`.
  Een vraag die door de toegangs- en invoercontrole komt, kost een embedding en een modelaanroep; een lege vraag of een
  geweigerde afzender niet. De vrager is `builderObjectId` uit het outputs-bestand; `BUILDER_OBJECT_ID=<ander object ID>`
  overschrijft het, voor de proef met iemand die niet op de allowlist staat. Zonder `builderObjectId` weigert de app in de
  dev-stand te starten. Zonder `http` in `ALLOWED_CHANNELS` geeft iedere vraag `blocked` met `unsupported_scope`.
- De auditregels van de lokale app staan in `.local/audit.jsonl`, één JSON-regel per turn (niet in Git; met vraag en antwoord).
  Bekijken: `tail -n 1 .local/audit.jsonl | python3 -m json.tool`. Een mislukte schrijfactie logt `audit_write_failed`.
  Sinds de commit van C08 eenheid C hebben de regels `schema_version` 2, met `rewritten_question`, `rewrite_tokens`,
  `rewrite_calls`, `timings.rewrite_ms` en `versions.rewrite_prompt`; regels van daarvoor hebben versie 1 zonder die
  velden, en het model van `packages/contracts` leest ze niet meer.
- In een Container App schrijft de app de auditregels naar Blob (sinds C06 eenheid A; design §15.3): container `audit` van
  `stpolbotpocneu01`, één Append Blob per dag (UTC) en replica, `core/<yyyy>/<mm>/<dd>/<replica>.jsonl`. De replicanaam zet
  Container Apps zelf (`CONTAINER_APP_REPLICA_NAME`); zonder die variabele weigert de app in Azure te starten. Je eigen
  account kan de container alleen lezen, dus lokaal blijft het `.local/audit.jsonl`. Drie pogingen per regel, samen
  hoogstens 27 seconden; daarna `audit_write_failed` in de applog. Bekijken:
  `az storage blob list --auth-mode login --account-name stpolbotpocneu01 --container-name audit --prefix core/<yyyy>/<mm>/<dd>/ --query "[].name" -o tsv`
  en `az storage blob download --auth-mode login --account-name stpolbotpocneu01 --container-name audit --name <pad> --file .local/audit-blob.jsonl`
  (met vraag en antwoord: niet delen, `.local/` staat niet in Git).

## Lokaal: de corpus-tool (sinds C03 eenheid A; geen Azure)
- `uv run polbot-corpus validate --source ~/Projects/polbot-source-corpus/documents`: sidecars, unieke
  `id`'s, bestandstypen en `access`; iedere fout als één regel `polbot-corpus: ...` en exitcode 1.
- `uv run polbot-corpus build --source ~/Projects/polbot-source-corpus/documents --out build/`: valideert
  eerst, schrijft dan `build/corpus.jsonl` (één chunk per regel) en `build/manifest.json` (corpuscommit en
  aantal chunks per document). `build/` staat niet in Git; een tweede run geeft dezelfde bestanden.
- Chunkgrootte en overlap komen uit `config/application.yaml` (`chunkSizeTokens`, `chunkOverlapPercent`),
  gemeten met `tiktoken` (`cl100k_base`). Buiten de root van de repository: `--config <pad>`. Die codering downloadt `tiktoken` bij de eerste `build` eenmalig.
- De corpuscommit is de `HEAD` van de corpusrepository: commit daar vóór een build.
- De pagina van de verwijzingen (C18 eenheid S): `uv run python -m polbot_corpus.graph_view --in build/graph.json --corpus build/corpus.jsonl --out build/graph-view.html`,
  dan `open build/graph-view.html`. Een statische pagina in 3D, zonder server; de bibliotheek komt van esm.sh,
  dus de browser heeft netwerk nodig. `graph.json` komt van `uv run python -m polbot_corpus.graph_build --in build/corpus.jsonl --out build/graph.json --stop-after structure`;
  draai beide opnieuw na een nieuwe corpus-build. De pagina bevat de hele tekst van het corpus (de detailkaart, eenheid S3):
  alleen onder `build/`, nooit in Git, en niet doorsturen.
  `--style polbot` (zonder de optie) of `--style purple-night` kiest de kleuren; de stijlen staan in `graph_view_themes.py` (C18 eenheid S2).

## De bronnen publiceren en de index bouwen (sinds C03 eenheid B; design §13.2, §13.7)
Vooraf: `az login`, en de foundation is uitgerold (de namen komen uit haar outputs). `corpusPath` in
`config/environments/sandbox.yaml` is verplicht: het pad naar de corpusrepository, vanaf de root van deze repository.
- `pwsh ./scripts/publish-sources.ps1 -Environment sandbox` zet de bronbestanden en sidecars uit `documents/` in de container
  `sources` van `stpolbotpocneu01`, onder `<corpuscommit>/` (`az storage blob upload-batch --auth-mode login --overwrite`,
  één aanroep per bestandstype met `--pattern`: `*.pdf`, `*.docx`, `*.md`, `*.yml`). Het neemt wat in de map staat, ook wat
  nog niet gecommit is; andere bestanden, zoals `.DS_Store`, blijven lokaal. De typen zijn die van `polbot-corpus validate`
  (`discover.py`); een Pester-test houdt ze gelijk. Een tweede run op dezelfde commit overschrijft dezelfde blobs. Een
  geweigerde upload (rol werkt nog door) probeert het tot vijf keer, een minuut na elkaar. Met `-WhatIf` uploadt het niets.
- Bekijken: `az storage blob list --auth-mode login --account-name stpolbotpocneu01 --container-name sources --prefix <corpuscommit>/ --query "[].name" -o tsv`.
- `pwsh ./scripts/build-corpus.ps1 -Environment sandbox` draait `polbot-corpus validate`, `build` (naar `build/`) en `index`,
  en stopt bij de eerste die faalt. Met `-WhatIf` valideert en bouwt het, en blijft de index zoals hij is.
- Los: `uv run polbot-corpus index --in build/corpus.jsonl --environment sandbox`. Het leest Search-endpoint, indexnaam,
  Foundry-endpoint en embeddingdeployment uit `.local/outputs.sandbox.json`, en analyzer en dimensies uit
  `config/application.yaml` (`searchAnalyzer`, `embeddingDimensions`). Het embedt eerst alles (64 chunks per aanroep;
  faalt dat, dan blijft de oude index staan), verwijdert dan de index, maakt hem opnieuw en uploadt (100 per aanroep),
  en controleert dat het aantal documenten gelijk is aan het aantal chunks. Een geweigerde aanroep (401 of 403) probeert
  het tot tien keer, een minuut na elkaar. Aanmelden met `DefaultAzureCredential`, lokaal dus de `az login`.
- Zolang `index` loopt, is de index leeg of half gevuld: een vraag aan de bot geeft dan geen of een onvolledig antwoord.
- Het adres van Search, voor de twee commando's hieronder: `SEARCH=$(az deployment group show --name foundation --resource-group rg-polbot-poc-neu-01 --query properties.outputs.searchEndpoint.value -o tsv)`.
- Aantal documenten: `az rest --method get --url "$SEARCH/indexes/polbot-corpus/docs/\$count?api-version=2026-10-01" --resource https://search.azure.com`.
- Een testvraag met de security filter: `az rest --method post --url "$SEARCH/indexes/polbot-corpus/docs/search?api-version=2026-10-01" --resource https://search.azure.com --headers Content-Type=application/json --body "{\"search\": \"proeftijd\", \"filter\": \"access/any(a: search.in(a, 'all-employees'))\", \"select\": \"id,title,section\", \"top\": 3}" --query "value[].{id:id, titel:title, sectie:section}" -o table`.

## Container-runtime installeren (eenmalig, Colima)
- `brew install colima docker docker-buildx`: de Linux-VM met de Docker-engine,
  het `docker`-commando en de buildx-plugin.
- Voeg aan `~/.docker/config.json` toe: `"cliPluginsExtraDirs": ["/opt/homebrew/lib/docker/cli-plugins"]`,
  anders vindt `docker` de buildx-plugin niet (melding van brew).
- Stond hier eerder Docker Desktop, haal dan `"credsStore": "desktop"` uit dat bestand:
  zonder Docker Desktop faalt anders elke build met `docker-credential-desktop: executable file not found`.
- `brew services start colima` start Colima voortaan bij het inloggen; zonder dat start je hem met `colima start`.

## Lokaal: de image (container-runtime nodig, design §14.1)
- `colima start` start de Linux-VM met de Docker-engine; `colima stop` zet hem uit,
  `colima status` laat zien of hij draait. Met Docker Desktop: open de app.
- `docker info` laat zien of de engine bereikbaar is.
- `docker build -f apps/orchestrator/Dockerfile -t orchestrator:local .`
- `docker run --rm -p 8000:8000 -e CONTAINER_APP_NAME=local -e ALLOWED_USER_OBJECT_IDS='[]' -e TENANT_ID=... orchestrator:local`,
  daarna `curl -s localhost:8000/health/live`. De image heeft geen outputs-bestand: geef de waarden per omgeving
  mee zoals Bicep ze in Azure zet (`TENANT_ID`, `SEARCH_ENDPOINT`, `SEARCH_INDEX_NAME`, `FOUNDRY_ENDPOINT`,
  `CHAT_DEPLOYMENT_NAME`, `EMBEDDING_DEPLOYMENT_NAME`, `STORAGE_BLOB_ENDPOINT`, `ORCHESTRATOR_IDENTITY_CLIENT_ID`,
  `ALLOWED_USER_OBJECT_IDS`); verzonnen waarden volstaan voor de healthcheck. Ontbreekt er een, dan start hij niet.
- `docker run --rm orchestrator:local id -u` geeft `10001`: geen root.
- Dezelfde architectuur als Azure: `docker build --platform linux/amd64 ...` en `docker run --platform linux/amd64 ...` (emulatie, ongeveer twee keer zo traag).
- `docker image prune` ruimt oude lokale images op. Een lokale image gaat nooit naar de registry.

## Uitrollen
- Alles in één keer: `pwsh ./scripts/deploy.ps1 -Environment sandbox`, eerst met `-WhatIf`. Het draait
  `deploy-foundation.ps1`, `deploy-app.ps1`, `publish-sources.ps1` en `build-corpus.ps1` na elkaar en stopt bij de eerste
  stap die faalt (exitcode 1).
- Een losse stap: `pwsh ./scripts/deploy-foundation.ps1 -Environment sandbox` of `pwsh ./scripts/deploy-app.ps1 -Environment sandbox`,
  ook met `-WhatIf`. Welke stap bij welke wijziging: design §12.4, "Welke stap wanneer".
- De tag van de image kiest `deploy-app.ps1` zelf: de korte commit-hash, en bij een werkmap met wijzigingen of nieuwe bestanden
  de hash met een tijdstempel in UTC (`30f6a8e-20261127205741`). Staat de tag al in de registry, dan bouwt het niets
  ("nothing to build"). Commit dus vóór een uitrol: een vuile werkmap bouwt altijd een nieuwe image.
- `-ImageTag <tag>` rolt een image uit die al in de registry staat, zonder build; ontbreekt de tag, dan stopt het script meteen.
- Faalt de uitrol van `app.bicep`, dan probeert het script het na een minuut één keer opnieuw (een pull- of Key Vault-rol die nog
  doorwerkt). Ook bij een fout in de template: dan faalt de tweede poging ook.
- Een fout eindigt altijd met één regel `<script>.ps1: <melding>` en exitcode 1.
- Na een uitrol staan de outputs en de waarden voor de lokale app in `.local/outputs.sandbox.json` (niet in Git): de secties
  `environment`, `foundation` en `app`. Bekijken: `cat .local/outputs.sandbox.json`.
- `deploy-foundation.ps1` controleert eerst `config/rbac/assignments.csv` (iedere rol moet in de tabel van
  `infra/modules/rbac.bicep` staan) en schrijft `infra/.generated/assignments.json`, ook met `-WhatIf`. Alleen dat bestand:
  `pwsh ./scripts/deploy-foundation.ps1 -Environment sandbox -GenerateOnly`. Sinds C02 nodig voor `az bicep build` van `foundation.bicep`:
  die leest het bestand en geeft iedere module de rollen voor haar eigen `scopeKey` (design §12.3).
- `deploy-foundation.ps1` controleert ook de modelsleutels van `config/application.yaml` (naam, versie, deploymenttype en
  capaciteit van beide modellen): een lege waarde stopt het script vóór de uitrol. `deploy-app.ps1` doet dezelfde controle,
  samen met `turnTimeoutSeconds` en `finalMessageTimeoutSeconds`, die `app.bicep` leest (sinds C05 eenheid C).
- Wat `app.bicep` op de Container App zet (sinds C05 eenheid C; design §12.1): altijd `TENANT_ID`, `SEARCH_ENDPOINT`,
  `SEARCH_INDEX_NAME`, `FOUNDRY_ENDPOINT`, `CHAT_DEPLOYMENT_NAME`, `EMBEDDING_DEPLOYMENT_NAME`, `STORAGE_BLOB_ENDPOINT`,
  `ORCHESTRATOR_IDENTITY_CLIENT_ID`, `ALLOWED_USER_OBJECT_IDS` (een JSON-lijst, zoals `["<object ID>"]`) en `IMAGE_TAG`;
  zodra `botClientId` in de omgevingsconfiguratie staat ook `CLIENT_ID` en `CLIENT_SECRET` (een verwijzing naar Key Vault).
  De endpoints leest het van Storage, Search en Foundry zelf, op naam gevonden; de deploymentnamen zijn de modelnamen uit
  `config/application.yaml`. `httpChatMode` en `logLevel` komen uit de image, `CONTAINER_APP_NAME` en
  `CONTAINER_APP_REPLICA_NAME` van Container Apps zelf. De grace period (`terminationGracePeriodSeconds`) is
  `turnTimeoutSeconds` plus `finalMessageTimeoutSeconds` plus 30: 165 seconden.
- De probes (sinds C05 eenheid C ook een startup-probe): de startup-probe vraagt `/health/live` tot tien keer, om de 10
  seconden; pas daarna beginnen de liveness- en de readiness-probe. Een start mag dus ongeveer 100 seconden duren. Zonder
  startup-probe herstart de liveness-probe, met de standaardwaarden van Azure (3 keer falen, om de 10 seconden), een start die
  langer duurt dan ongeveer 30 seconden. Tien is het grootste aantal mislukte pogingen dat Azure toestaat.
- Aan het eind van `deploy-app.ps1` staat een readiness-check zonder modelaanroep (sinds C05 eenheid C): het wacht tot de
  nieuwste revisie ook de revisie is die klaar is en verkeer krijgt (tot vijf minuten, om de 15 seconden), en vraagt dan
  `/health/ready` op het eigen adres van die revisie (`https://<app>--<suffix>.<domein>`, uit
  `az containerapp revision show`). Alleen die revisie beantwoordt dat adres; een inactieve revisie geeft er 404 (gezien op
  28 november 2026). Geen 200, of een revisie die niet klaar komt, laat het script falen; zolang een nieuwe revisie niet start,
  beantwoordt de oude het adres van de app, en de melding noemt beide revisies. Waarom een revisie niet start: de systeemlogs
  (`az containerapp logs show ... --type system`) en de applog. Met `-WhatIf` draait de check niet.
- Aan het eind van `deploy-foundation.ps1` staat de readiness-check (sinds C02): met jouw eigen Entra-token telt het de
  indexen van Search en vraagt het één embedding op (een modelaanroep). Een nieuwe rol kan 5 tot 10 minuten nodig hebben:
  iedere aanroep wordt tot tien keer geprobeerd, een minuut na elkaar, en `az` drukt bij iedere mislukte poging zijn fout af.
  Zonder `builder`-regels in `assignments.json` slaat het de check over.
- Beide scripts rollen uit via het parameterbestand van de omgeving (`infra/environments/sandbox.{foundation,app}.bicepparam`,
  sinds C01 eenheid A); dat kiest de omgeving, en dat van `app.bicep` leest de tag uit `IMAGE_TAG`, die `deploy-app.ps1` zet.
- Tag van de draaiende image: `az containerapp show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --query "properties.template.containers[0].image" -o tsv`.
- `az deployment group show --name foundation --resource-group rg-polbot-poc-neu-01 --query properties.outputs`
  toont de outputs van de foundation: `registryName` en `keyVaultName`, sinds C02 ook `storageAccountName`,
  `storageBlobEndpoint`, `searchServiceName`, `searchEndpoint`, `foundryName`, `foundryEndpoint`, `chatDeploymentName`,
  `embeddingDeploymentName` en `orchestratorIdentityClientId` (design §12.2).
- De what-if van `app.bicep` zonder wijziging eindigde tot C05 eenheid C met `no changes that what-if can see`, met drie
  regels `unknown` (de registry-server, de image en het endpoint van de bot: what-if rekent `reference()` niet uit,
  dus ook een nieuwe tag staat daar) en negen `ignored` (standaardwaarden van Azure, in
  `config/whatif-noise.yaml`: vier van de Container App, drie van de botresource, twee van het Teams-kanaal).
- De what-if vóór de uitrol van C05 eenheid C (28 november 2026): 14 regels `change`, alle op de Container App: de
  omgevingsvariabelen per positie in de lijst (`env[0]` werd `TENANT_ID`, `env[1]` `SEARCH_ENDPOINT`, de rest nieuw),
  de startup-probe (`probes[0]: null -> {... "type":"Startup"}`) en `terminationGracePeriodSeconds: null -> 165`; vier regels `unknown` (de drie hierboven en de waarde van `SEARCH_ENDPOINT`)
  en dezelfde negen `ignored`. De nieuwe variabelen met een endpoint of de client-ID tonen de `reference(...)`-tekst in plaats
  van een waarde. `CLIENT_SECRET` staat niet in de samenvatting: in de volledige what-if staat hij nog als laatste, met
  `secretRef`. Verwachting, nog niet gezien: na de uitrol toont een what-if zonder wijziging die vier endpoint- en
  client-ID-waarden als `unknown`, dus zeven regels `unknown`.
- What-if maskeerde eerder de naam van het secret en `secretRef` als `*******`, ook bij `CLIENT_ID` en `TENANT_ID`. In de
  what-if van C05 eenheid C stonden de waarden onversleuteld, ook die van `ALLOWED_USER_OBJECT_IDS` en `CLIENT_ID`: deel de
  uitvoer niet.

## De Container App bekijken
- Adres: `az containerapp show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --query properties.configuration.ingress.fqdn -o tsv`
- `curl -s -o /dev/null -w '%{http_code}\n' https://<fqdn>/health/live` geeft `200`.
- Logs live: `az containerapp logs show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --follow --tail 50`
- Start- en pullfouten: hetzelfde met `--type system`.
- Replica's: `az containerapp replica list --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 -o table`
- Revisies: `az containerapp revision list --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 -o table`
- Nieuwste revisie, de revisie die klaar is, en het verkeer:
  `az containerapp show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --query "{latest: properties.latestRevisionName, ready: properties.latestReadyRevisionName, traffic: properties.configuration.ingress.traffic}"`
- De namen van de omgevingsvariabelen en de grace period, zonder waarden:
  `az containerapp show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --query "{env: properties.template.containers[0].env[].name, grace: properties.template.terminationGracePeriodSeconds}"`
- De allowlist (object ID's, niet delen):
  `az containerapp show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --query "properties.template.containers[0].env[?name=='ALLOWED_USER_OBJECT_IDS'].value | [0]" -o tsv`
- `curl -s -o /dev/null -w '%{http_code}\n' https://<fqdn>/health/ready` geeft `200`; `curl -s -o /dev/null -w '%{http_code}\n' -X POST https://<fqdn>/v1/chat` geeft `404` (D22).

## In de container kijken
- Portal: Container App `ca-polbot-api-poc-neu-01` → Monitoring → Console → kies de
  container en `/bin/bash` (of `/bin/sh`).
- Zelfde vanaf de terminal: `az containerapp exec --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --command bash`
- Daarin bijvoorbeeld `ls -la /app`, `ls /app/.venv/lib/python3.13/site-packages/polbot`, `id`, `env | sort`.
  De shell draait als uid 10001: kijken mag, in `/app` schrijven niet. `env` toont vanaf
  eenheid D ook `CLIENT_SECRET`: niet delen of in een screenshot laten zien.
- Lokaal dezelfde inhoud: `docker run --rm -it orchestrator:local bash`.
- Lagen van de image: `docker image history orchestrator:local`; in de portal: registry → Repositories → `orchestrator` → tag
  (manifest en lagen, geen losse bestanden).

## Registry
- De naam van de registry: `REGISTRY=$(az deployment group show --name foundation --resource-group rg-polbot-poc-neu-01 --query properties.outputs.registryName.value -o tsv)`.
- Tags: `az acr repository show-tags --name $REGISTRY --repository orchestrator --orderby time_desc -o table`
- Builds: `az acr task list-runs --registry $REGISTRY --top 5 -o table`
- Log van een build: `az acr task logs --registry $REGISTRY --run-id <run-id>`
- Een image weg: `az acr repository delete --name $REGISTRY --image orchestrator:<tag> --yes`

## Bot-registratie en secret (C00 eenheid D, eenmalig per omgeving; design §4.1, §12.4)
Vooraf: `teams login` en `az login` op dezelfde tenant (`teams status`), en de app is één keer uitgerold.
- `teams status` hoort `Sideloading: enabled` te tonen voor het account waarmee je in Teams zit. Staat er `not allowed for your account`
  terwijl "Upload custom apps" in het beleid Global aanstaat: wijs je account een eigen setup policy toe waarin het aanstaat
  (design §12.5, controle 2, stap 5). Zonder dat recht weigert Teams de installatie met "Permissions needed".
- `pwsh ./scripts/register-bot.ps1 -Environment sandbox -Name PolBot` draait `teams app create --azure` met subscription en
  resourcegroep uit de config en het adres van de Container App uit de uitrol, schrijft `botClientId` en `teamsAppId` in
  `config/environments/sandbox.yaml`. De CLI schrijft `CLIENT_ID`, `CLIENT_SECRET` en `TENANT_ID` naar `.env` in de
  repositorymap. Bij iedere run zet het daarna de gegevens van de app uit `config/teams-app.yaml` (vanaf C00 eenheid F):
  eerst de accentkleur (`teams app manifest update`), dan in één `teams app update` de scope `personal`, de ontwikkelaar,
  beide omschrijvingen, het versienummer en de iconen `assets/teams-app/color.png` en `outline.png` als ze er staan.
  Een foute waarde in de config (korte omschrijving langer dan 80 tekens, accentkleur niet `#` plus zes tekens) stopt
  het script vóór de eerste aanroep. Een tweede run registreert niets en verandert niets. Met `-WhatIf` doet het niets.
- Gegevens of iconen gewijzigd: verhoog `version` in `config/teams-app.yaml` (tussen aanhalingstekens), commit, draai
  `register-bot.ps1`, verwijder de app in Teams en voeg haar opnieuw toe; pas dan toont het installatiescherm de nieuwe
  gegevens. Het manifest bekijken: `teams app manifest download <teamsAppId>`.
- Valkuil van de Teams CLI 3.1.0: `teams app update <id> --version 1.1.0` drukt de versie van de CLI af en verandert
  niets, want `--version` is ook een optie van het hoofdprogramma. Schrijf `--version=1.1.0`; het script geeft iedere
  optie zo mee.
- Draai tot `.env` weg is geen `uv run pytest` of `uvicorn`: de SDK laadt dat bestand bij het importeren.
- `pwsh ./scripts/set-bot-secret.ps1 -Environment sandbox` leest `CLIENT_SECRET` uit `.env`, zet het in de vault, drukt
  alleen het ID van het secret af en verwijdert `.env`. Met `-WhatIf` leest het het bestand en verandert het niets. De naam
  van de vault komt uit de output `keyVaultName` van de foundation: ontbreekt die, draai dan eerst `deploy-foundation.ps1`.
  Hetzelfde script bij rouleren en na een teardown.
- Daarna `deploy-app.ps1` draaien. `config/environments/sandbox.yaml` staat niet in Git: bewaar het, want met een
  lege `botClientId` registreert een volgende run van `register-bot.ps1` een tweede bot.
- Vervaldatum van het secret: `az ad app credential list --id <botClientId> --query "[].endDateTime" -o tsv`.
  Noteer de datum in `docs/NOTES_PRIVATE.md` van `polbot-design` (N-02; design §8), niet in een bestand in Git.
- Installatielink opnieuw: `teams app get <teamsAppId> --install-link`
- Terug: `az bot delete --name <botClientId> --resource-group rg-polbot-poc-neu-01`, `az ad app delete --id <botClientId>`,
  de Teams-app verwijderen in de Developer Portal (de CLI kan dat niet), en `botClientId` en `teamsAppId` weer leeg maken.

## De botresource (vanaf C00 eenheid E in `app.bicep`; design §4.1)
De naam van de resource is `botClientId` uit `config/environments/sandbox.yaml`; `deploy-app.ps1` zet het endpoint.
- `az bot show --name <botClientId> --resource-group rg-polbot-poc-neu-01 --query "{endpoint:properties.endpoint, type:properties.msaAppType, sku:sku.name, network:properties.publicNetworkAccess}"`
- Het Teams-kanaal: `az bot msteams show --name <botClientId> --resource-group rg-polbot-poc-neu-01 --query "properties.properties.{enabled:isEnabled, environment:deploymentEnvironment}"`
  geeft `true` en `CommercialDeployment`.
- `teams app doctor <teamsAppId>` controleert registratie, Teams-kanaal, endpoint en secret in één keer.
- Single-tenant (D11): `az ad app show --id <botClientId> --query signInAudience -o tsv` geeft `AzureADMyOrg`.
- Manifest (D11): `teams app manifest download <teamsAppId>` drukt het manifest af; onder `bots` staat alleen de scope `personal`.

## Key Vault (vanaf C00 eenheid D; de naam sinds C01 eenheid A2)
De vault heet `kv-polbot-poc-neu-01`; de vorige, `kvpolbot<suffix>`, is op 27 november 2026 gepurged.
- `az keyvault secret show --vault-name kv-polbot-poc-neu-01 --name bot-client-secret --query "{id:id, enabled:attributes.enabled}"`
  Nooit zonder `--query`: dan drukt het commando de waarde af.
- De verwijzing op de app: `az containerapp show --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --query properties.configuration.secrets`
  toont naam, `keyVaultUrl` en identiteit, geen waarde.
- De variabelen van de container: hetzelfde met `--query "properties.template.containers[0].env"`; `CLIENT_SECRET` heeft alleen een `secretRef`.
- De rol van de identiteit op de vault: `az role assignment list --scope $(az keyvault show --name kv-polbot-poc-neu-01 --query id -o tsv) --query "[].{rol:roleDefinitionName, soort:principalType}" -o table`
  toont Key Vault Secrets User (ServicePrincipal) en Key Vault Secrets Officer (User).

## Een vault vervangen (C01 eenheid A2; design §12.4, "Een vault vervangen")
Als de naam van de vault wijzigt (andere naamvorm, `instance`), komt er een nieuwe vault naast de oude. Het
secret zelf verandert niet: het gaat van vault naar vault, en een nieuw client secret is niet nodig. In deze volgorde:
- De naam van de oude vault noteren; de volgende uitrol overschrijft de output:
  `az deployment group show --name foundation --resource-group rg-polbot-poc-neu-01 --query properties.outputs.keyVaultName.value -o tsv`
- `pwsh ./scripts/deploy-foundation.ps1 -Environment sandbox`: de nieuwe vault komt erbij, met beide rollen. De oude blijft staan.
- `pwsh ./scripts/set-bot-secret.ps1 -Environment sandbox -FromVault <oude vault>` kopieert het secret en drukt alleen het ID af.
  Het leest geen `.env` en verwijdert niets. Weigert de nieuwe vault de eerste aanroep (de rol werkt nog door), dan probeert het
  script het tot vijf keer, een minuut na elkaar. Een tweede run met dezelfde waarde maakt geen nieuwe versie.
- `pwsh ./scripts/deploy-app.ps1 -Environment sandbox` op een gecommitte werkmap: de Container App verwijst naar de nieuwe vault
  en krijgt een nieuwe revisie, die het secret daar leest. Faalt de uitrol op de verwijzing naar Key Vault, dan probeert het
  script het na een minuut één keer opnieuw; faalt ook dat, wacht dan en draai hetzelfde opnieuw. De oude revisie blijft intussen draaien.
- Controleren dat de bot op de nieuwe revisie antwoordt. Pas daarna de oude vault weg:
  `az keyvault delete --name <oude vault> --resource-group rg-polbot-poc-neu-01` en `az keyvault purge --name <oude vault>`.
  Tussen die twee haalt `az keyvault recover --name <oude vault>` hem nog terug; de purge is definitief.
- Daarna hoort `az keyvault list-deleted` leeg te zijn.

## Storage, Search en Foundry (C02; design §12.4, §17)
Storage staat in North Europe, Search en Foundry in Sweden Central (`searchRegion`, `aiRegion`). Nergens een key:
alles loopt via Entra-rollen uit `config/rbac/assignments.csv`.
- Keys uit (D21): `az search service show --name srch-polbot-poc-swc-01 --resource-group rg-polbot-poc-neu-01 --query disableLocalAuth`,
  `az cognitiveservices account show --name aif-polbot-poc-swc-01 --resource-group rg-polbot-poc-neu-01 --query properties.disableLocalAuth`
  geven `true`; `az storage account show --name stpolbotpocneu01 --resource-group rg-polbot-poc-neu-01 --query allowSharedKeyAccess` geeft `false`.
- Modeldeployments: `az cognitiveservices account deployment list --name aif-polbot-poc-swc-01 --resource-group rg-polbot-poc-neu-01 --query "[].{naam:name, model:properties.model.name, versie:properties.model.version, type:sku.name, capaciteit:sku.capacity}" -o table`.
  Een deployment heet naar zijn model; een ander model in `config/application.yaml` geeft een nieuwe deployment naast de
  oude, die je daarna met `az cognitiveservices account deployment delete` weghaalt (N-01).
- Quotum in Sweden Central: ``az cognitiveservices usage list -l swedencentral --query "[?limit > `0`].{quota:name.value, limit:limit, used:currentValue}" -o table``.
- Rollen van de orchestrator, ook die op een resource: `az role assignment list --all --assignee <principalId van id-polbot-orchestrator-poc-neu-01> --query "[].{rol:roleDefinitionName, scope:scope}" -o table`.
  Zonder `--all` ontbreken de rollen op een resource.
- Agent 365-logging staat uit (`a365LoggingEnabled: false` in `foundry.bicep`, besluit van 27 november 2026).
  `az cognitiveservices account show` geeft voor die eigenschap `null` (een oudere API-versie); zo zie je haar wel:
  `az rest --method get --url "https://management.azure.com/subscriptions/<subscriptionId>/resourceGroups/rg-polbot-poc-neu-01/providers/Microsoft.CognitiveServices/accounts/aif-polbot-poc-swc-01?api-version=2026-09-01" --query "{logging:properties.a365LoggingEnabled, status:properties.a365Status}"`
  geeft `false` en `Disabled`.
- Een mislukte uitrol van de foundation laat de modules staan die wel lukten, maar de uitrol `foundation` heeft dan geen
  outputs: `deploy-app.ps1` en `set-bot-secret.ps1` werken pas weer na een geslaagde run van `deploy-foundation.ps1`.
- Search Basic kost ongeveer € 2,20 per dag zolang de service bestaat en kan niet worden gepauzeerd (design §16).

## Pauzeren en hervatten (sinds C20; design §12.4, §16.2)
- Pauzeren: `pwsh ./scripts/pause-environment.ps1 -Environment sandbox`. Het script toont eerst wat het doet, vraagt een
  ja en daarna de naam van de omgeving, en zet dan de Container App op `minReplicas` 0 (een nieuwe revisie) en
  verwijdert de Search-service met haar index. Registry, Storage, vault, Foundry, bot en Log Analytics blijven staan:
  daarna ongeveer € 5 per maand in plaats van € 76. Met `-WhatIf` toont het alleen het plan. Een tweede pauze verandert
  niets; met `searchSku: free` blijft Search staan.
- Tijdens de pauze: de bot staat nog in Teams; een vraag maakt een replica wakker en eindigt met outcome `error`, met
  een auditregel. Nog niet gezien (C20 eenheid B).
- Hervatten: `pwsh ./scripts/deploy.ps1 -Environment sandbox`. Dat maakt Search opnieuw aan met de rollen uit de CSV,
  zet `minReplicas` terug uit `sandbox.yaml` en bouwt de index. Tot de index staat en de rollen doorwerken (5 tot
  10 minuten), eindigt iedere vraag met `error`: niet vlak voor een demo. Hoe lang het duurt en of de Search-naam
  meteen weer vrij is, laat de eerste keer zien; faalt `deploy-foundation.ps1` op Search, wacht dan en draai opnieuw.
- Draai `switch-region.ps1` niet tijdens een pauze.

## Opruimen en terugdraaien
- De app weg: `az containerapp delete --name ca-polbot-api-poc-neu-01 --resource-group rg-polbot-poc-neu-01 --yes`.
  De image in de registry en de foundation blijven staan; `deploy-app.ps1` zet de app terug.
