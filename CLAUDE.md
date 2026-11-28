# PolBot solution repository

This repository holds the code of PolBot: the orchestrator, the corpus tool,
the infrastructure and the deploy scripts. The design and the backlog live in
the sibling repository `~/Projects/polbot-design` (from here:
`../polbot-design`). `docs/design` is a local symlink to its `docs/` folder;
it is not in Git. `docs/NOTES.md` here holds the builder's commands for building,
deploying and inspecting; update it in the same unit when a script, resource or
name it mentions changes.

Read `../polbot-design/CLAUDE.md` first. It holds the language rules, where
the design, the backlog and the notes are, the rule that the design is the
source of truth, and the working rules. All of it applies here. The line
below imports that file.

@../polbot-design/CLAUDE.md

That file also holds "Working in units": how to work, stop for review,
commit and deploy. The sections below are the rules for code and tests. This
is their only copy.

## Code conventions

One principle in every language: build from small parts, keep each piece of
logic in one place, and keep I/O and config reading at the edges. The top layer
only composes. Be pragmatic: no abstraction before its second use, apart from
the ports the design names.

### Style: functional, pragmatic, readable

The builder reads all code by hand and must be able to follow it. The style is
inspired by functional programming and stays pragmatic.

- Prefer a plain function with simple input and simple output. Data goes in as
  arguments and comes out as a return value; nothing changes on the side.
- Build bigger behaviour by composing small functions. Lower-order functions do
  one thing and know nothing of their callers. Higher-order code combines them
  and reads like the steps of the task.
- Use a function that takes or returns a function where it removes real
  duplication or passes in a dependency: a clock, a retry, a predicate. Not to
  be clever.
- Go from generic to specific. A generic part knows nothing about PolBot and
  takes everything as parameters; the specific layer on top fills in PolBot's
  values. This holds for Python modules, Bicep modules and pipeline templates.
- Keep indirection shallow. From an entry point (a route, a handler, a Bicep
  entry file, a script) a reader reaches the line that does the work in at most
  three steps. A layer that only passes its arguments on does not exist.

Readability and scope:

- Write the simplest code that does the task. No parameter, config key, error
  handling, fallback or feature that the PBI or the design does not ask for.
  Ideas for more go under open questions.
- A function fits on one screen (about 40 lines) and nests at most three
  levels. One subject per file. A unit stays under about 300 lines of non-test
  code; say so and split it when it grows.
- No clever constructs: no metaprogramming, no decorators of our own, no dynamic
  attributes, no nested comprehensions. The code reads from top to bottom.
- No leftovers: no dead code, no commented-out code, no TODO without a PBI.
- Names say what a thing is, in the words of the design.
- No new dependency without the builder's approval.
- Touch only the files of this unit. No refactoring or reformatting on the way.
- Never read `.env` yourself, never print a secret, never run a command whose
  output contains one: `az keyvault secret show` only with `--query` on
  metadata. A script that the builder runs may read `.env`
  (`set-bot-secret.ps1`); its tests use made-up content.

Docstrings and comments:

- Every module, class and function has a docstring. The first line says what
  it does, in one sentence a reader can check against the code. Add more only
  for what the signature does not show: units, order, what an empty result
  means. Then use Google style (`Args:`, `Returns:`, `Raises:`). Do not repeat
  the type hints.
- Write code in paragraphs. Lines that belong together form a block; blocks
  are separated by one blank line; a block starts with a one-line comment that
  says what it does, in the words of the task. A function of two or three
  lines is one block and needs no such comment.
- Any other comment says why, not what: a choice that is not obvious, a
  pitfall, a design section. No comment that repeats the line below it.
- Bicep: a header comment in each file that says what it is and whether it is
  generic or specific; `@description` on every parameter and output; one
  comment line above each resource or group of resources that belong together.
- PowerShell: comment-based help (`.SYNOPSIS`, and `.PARAMETER` where the name
  does not say it) on every script and function; the same paragraphs.
- Tests need no docstring: the name says the behaviour. Arrange, act and
  assert are three paragraphs.

Reference files: none yet. Until the builder has corrected real files to
taste, read `../polbot-design/docs/templates/style-examples.md` before
writing the first code in a language. Corrected files are then listed here and
new code follows them. A correction the builder gives twice becomes a rule in
this file.

General:
- Follow the folder layout of design §8. Do not move folders.
- No secret, key, tenant-specific value or resource name in code. Values come
  from `config/` or from deployment outputs.
- A unit that changes a value in `config/teams-app.yaml` or an icon in
  `assets/teams-app/` also raises `version` in that file (design §12.4): the
  next patch number, unless the builder names another. Name the new number at
  the review stop, so the builder can change it before the commit.
- Check SDK and CLI usage against current documentation; do not rely on memory
  for the Teams SDK, the Teams CLI or Bicep details.

### Python

- Tooling is `uv`, always: `uv sync`, `uv add <pkg>`, `uv run <command>`.
  Never `pip install`, `python -m venv` or Poetry. `uv.lock` is committed.
  One uv workspace at the repository root; the Python version is pinned in
  `.python-version` and matches the Dockerfile.
- Functional core, imperative shell. Decisions are pure functions on immutable
  data (frozen dataclasses or frozen Pydantic models): no I/O, no clock, no
  environment. Adapters do the I/O. `ChatService` composes them.
- Ports are `typing.Protocol` classes. Adapters implement them; dependencies
  are passed through the constructor. No module-level clients or singletons.
- Channels (`channels/`, `api/`) contain no retrieval, model or audit logic.
- One Pydantic settings object, created at startup. No `os.environ` and no
  file reading for config anywhere else.
- Type hints on everything. `async` for I/O. Adapters raise typed errors;
  `ChatService` turns them into outcomes. No bare `except`.
- Functional and Pythonic: functions and frozen data first; a comprehension or
  a generator rather than chains of `map`, `filter` and `reduce`; a closure or
  `functools.partial` to bind a dependency. No currying, no point-free style,
  no FP library.
- A class is right where something holds state or a client: an adapter, the
  settings object, `ChatService` with its ports. A class with one method and no
  state is a function. No inheritance trees.
- A FastAPI route or a Teams handler is three steps: read the request, call the
  service, shape the response. `create_app(settings, ...)` builds the app from
  its dependencies; nothing is created at import time.
- Logs carry IDs and outcomes, never question text, answer text or a SAS link.
- Checks: `uv run ruff check`, `uv run ruff format --check`, `uv run pyright`,
  `uv run pytest`. Ruff enforces the docstrings (rule set `D`, Google
  convention); tests are exempt.

### Bicep

- Three layers: entry points (`foundation.bicep`, `app.bicep`) compose; modules
  (`infra/modules/`, one per resource type or concern) declare resources;
  `naming.bicep` holds exported functions only.
- Generic to specific: a module is generic. It knows one resource type, takes
  names and settings as typed parameters and knows nothing about PolBot,
  environments or config files. The entry points are specific: they read
  config, compute names and call modules. Two levels only: a module does not
  wrap another module, and no module exists only to rename parameters.
- Only entry points read config (`loadYamlContent`, `loadJsonContent`).
  Modules receive typed parameters; `naming.bicep` reading `naming.yaml` is the
  one exception.
- A module is a contract: `@description` on every parameter and output,
  user-defined types for object parameters, outputs limited to what callers
  need, never a secret in an output.
- Resource names come from the naming functions through `import`, never from a
  module output. Role assignment names are `guid(scope, principalId, roleId)`.
- Each resource module applies the role rows for its own scope.
- Own thin modules in M0; no registry (AVM) modules.
- Checks: `az bicep build`, `az bicep lint`, `what-if` before a deployment; a
  second deployment changes nothing.

### PowerShell

- PowerShell 7, runs on macOS and Windows. No bash scripts.
- Every script: `[CmdletBinding()]`, typed `param`, `Set-StrictMode -Version Latest`,
  `$ErrorActionPreference = 'Stop'`. Approved Verb-Noun names for functions.
- No `#Requires -Modules` in a script: under `pwsh -File` (7.7) such a script
  ends with exit code 0 even after `exit 1`. The manifest requires the modules;
  a script loads it with `$WhatIfPreference` off, as the scripts do now.
- A script is thin and does one thing: read parameters, call functions from
  the base. It imports `scripts/lib/PolBot.psd1` and nothing else. `deploy.ps1`
  only runs the other scripts in order.
- The base is one module with one entry, the manifest `scripts/lib/PolBot.psd1`,
  and one `.psm1` per subject behind it (`NestedModules`; design §12.4, "De
  basis"). Generic to specific: a generic module knows nothing of PolBot and
  takes everything as parameters (calling `az`, the what-if summary, the image
  tag); a specific module fills in PolBot's values (config, outputs, the CSV
  roles). A new subject is a new module, not a longer one; a module stays well
  under 300 lines. Name in a module's header comment which other modules it uses.
- Functions that compute or validate are separate from functions that call
  `az`, `git` or `teams`. One function wraps each CLI: retry, exit code, one
  error format.
- One error format: a script prints `<script>.ps1: <message>` on a failure and
  exits with 1. A script that runs another with `&` checks `$?` after it.
- Pester: one `tests/scripts/<Module>.Tests.ps1` per module. Mock a CLI (`az`,
  `teams`, `git`) with `-ModuleName` of the module that calls it; never mock our
  own functions. A test file removes the module and imports the manifest again
  in `BeforeAll`, not with `-Force`: with `-Force` a later file in the same run
  kept calling the functions of the first import, and its mocks missed them.
- Never print a secret value.
- Checks: PSScriptAnalyzer; Pester for the computing and validating functions.

### Pipelines (Azure DevOps YAML)

- Generic to specific: `templates/run-script.yml` is the generic part; a
  pipeline is a few lines on it: a script name and parameters. No rollout
  logic and no inline scripts in YAML; no secrets.
- Add a template only when a second pipeline needs it.

### Svelte and TypeScript

The live view (`apps/liveview/`, design §4.3) is the only frontend in M0. The
style rules above hold here too: plain functions, composition, about 40 lines
per function, no clever constructs, no leftovers, names from the design.

Tooling:

- Yarn 4, run in `apps/liveview/` only. The release is committed in
  `.yarn/releases/` and named by `yarnPath` in `.yarnrc.yml`, which also sets
  `nodeLinker: node-modules` (SvelteKit writes `$app/tsconfig` into
  `node_modules`), `defaultSemverRangePrefix: ""` and `enableTelemetry: false`.
  `packageManager` in `package.json` names the same version. No npm, pnpm or
  Bun, no global packages.
- `yarn install --immutable` installs from `yarn.lock`, which is committed.
  `yarn add <pkg>` only after the builder approved the package; a new package,
  also a dev dependency, needs that approval, like a Python one.
- Node is pinned in `apps/liveview/.nvmrc` and in `engines` of `package.json`.
- Run scripts as `yarn run <script>`: `check` is a built-in of Yarn 1.

SvelteKit 3, not 2:

- Before writing code that uses a Svelte or SvelteKit API, read its page at
  svelte.dev; the SvelteKit 3 migration guide lists what changed. Nothing from
  memory of SvelteKit 2 or Svelte 4: no `svelte.config.js`, `$lib`,
  `$app/stores`, `$app/environment`, `base` from `$app/paths`, `export let`,
  `on:click`, `$:` or `<slot>`.
- Built to static files with `@sveltejs/adapter-static` in SPA mode:
  `ssr = false` in the root `+layout.ts`, `fallback: 'index.html'`, base path
  `/liveview`. All config lives in the `sveltekit()` plugin in
  `vite.config.ts`. `tsconfig.json` extends `$app/tsconfig`.
- Imports from `src/lib` use `#lib/…` with the file extension
  (`#lib/core/frames.ts`).
- No file name with a `server` or `remote` segment and no folder named
  `server`: SvelteKit 3 treats them as server-only or remote modules.

Svelte 5:

- Runes only: `$state`, `$state.raw`, `$derived`, `$effect`, `$props`. No
  `svelte/store`, no state library.
- Shared state is one `.svelte.ts` module in `lib/state/`. It exports an
  object or functions, never a `$state` variable that is reassigned.
- Data from the orchestrator (the graph, a trace) is held in `$state.raw` and
  replaced as a whole, never changed in place.
- `$derived` for anything computed from state. `$effect` only to talk to
  something outside Svelte, never to copy one state into another.

Structure, the same split as in Python:

- `routes/+page.svelte`: the one route; it only composes.
- `lib/contracts/`: types of the graph and the trace, written by hand after
  `polbot_contracts`.
- `lib/core/`: pure functions on plain, readonly data (a trace to frames). No
  DOM, no fetch, no clock, no runes; time comes in as an argument.
- `lib/api/`: all I/O: the graph, the event stream, the question to
  `/v1/chat`. One function builds every address from the base path; no other
  file types an address. Only addresses of the page's own origin.
- `lib/state/`: one module with the graph, the current trace and the
  playback.
- `lib/components/`: components that only draw.

Components and style:

- One component per file, small: under about 150 lines with markup and style.
  Props in, callbacks out (`onselect`). No component fetches or imports from
  `lib/api/`.
- `GraphCanvas.svelte` is the only file that knows the 3D library. It mounts
  the renderer with an attachment (`{@attach}`) whose cleanup disposes of it,
  because a WebGL context leaks otherwise. It hands the library a copy of the
  graph: the library writes positions into the objects it gets.
- TypeScript strict. No `any`, no `@ts-ignore`; a cast with `as` only where
  JSON comes in, in `lib/api/`. `const` and readonly data; a function returns
  a new value and does not change its arguments. A `function` declaration for
  an exported function, an arrow function for a callback.
- No UI kit, no CSS framework: the scoped `<style>` of each component and one
  `src/app.css` with CSS custom properties for colour and spacing. One fixed
  dark theme. With reduced motion asked by the browser, the end state shows
  at once.
- Comments: each module starts with a `/** … */` comment that says what it
  holds; each exported function and type has a TSDoc comment whose first line
  says what it does; `@param` and `@returns` only for what the types do not
  show. Each component starts with `<!-- @component … -->` saying what it
  draws. The paragraph rule above holds.
- The console carries IDs and outcomes, never question or answer text. The
  page holds no token or key.

Tests:

- Vitest, in the Node environment, no network. A test sits next to its
  module: `*.test.ts`, or `*.svelte.test.ts` where it uses runes. The name is
  the behaviour: `test('seeds light first', …)`.
- `lib/core/`: every function. `lib/state/`: every change of the playback.
  `lib/api/`: the function that builds the addresses, with base path
  `/liveview`.
- What depends on SvelteKit 3 is proven by a test, not by reading: the build
  check (`yarn run test:build`, after `yarn run build`) reads `build/` and
  asserts that `index.html` exists, that every script and stylesheet in it
  resolves under `/liveview/_app/`, and that no file lies outside those.
- No component tests in M0; what only shows in the browser is checked by
  hand and recorded in the PBI.

Checks, in `apps/liveview/`: `yarn run check` (svelte-check), `yarn run lint`
(ESLint and `prettier --check`), `yarn run test`, `yarn run build` and
`yarn run test:build`.

## Tests

Design §14.1 is the test strategy. In short:

- Write tests in the same unit of work as the code, not afterwards. A unit
  without its tests is not ready for review.
- `tests/unit/`: pure functions and `ChatService` with fake ports; every path
  to an outcome. `tests/contract/`: the invariants of design Appendix B and the
  Teams SDK coupling. Both run without network on every change.
- `tests/integration/`: adapters against the real sandbox, marked
  `integration`, run after a deployment and before a review, not by default.
- `tests/scripts/`: Pester. Infrastructure is tested by build, lint, `what-if`,
  a second deployment that changes nothing, and a readiness check.
- Use fakes of our own ports, not mocks of our own code; they live in
  `tests/fakes/`, one per port. Inject clock and ID generation. A bug fix
  starts with a failing test.
- One behaviour per test, and the name says the behaviour:
  `test_zero_hits_makes_no_model_call`.
- No coverage percentage in M0: every outcome and every invariant has a test
  that names it.
- What only shows in Teams is checked by hand and recorded with a date under
  Findings in the PBI.
