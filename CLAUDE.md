# PolBot solution repository

This repository holds the code of PolBot: the orchestrator, the corpus tool,
the infrastructure and the deploy scripts. The design and the backlog live in
the sibling repository `~/Projects/polbot-design` (from here:
`../polbot-design`). `docs/design` is a local symlink to its `docs/` folder;
it is not in Git.

Read `../polbot-design/CLAUDE.md` first. It holds the language rules, where
the design, the backlog and the notes are, and the rule that the design is the
source of truth. All of it applies here. The line below imports that file.

@../polbot-design/CLAUDE.md

The sections below are the rules for code. This is their only copy.

## Working in units

The builder reviews everything by hand. Work in units and stop after each one.

- A unit is a coherent change the builder can review in one sitting: usually
  one to four tasks of a PBI that belong together, such as one module with its
  tests, or one script with the config it reads. Judge the size yourself. Never
  more than one PBI; smaller when the change is risky or touches security.
- At the end of a unit, stop. Do not start the next one. Present:
  1. what changed, as a list of files;
  2. how to check it: the commands to run and what to look at;
  3. what was tested, what was only compiled or designed, what could not be tested;
  4. open questions and anything that deviates from the design;
  5. the order in which to read the files, one sentence per new function, and
     the part you are least sure of.
- Where a unit says *Plan first*: before writing code, present the functions
  with their signatures and one sentence each, and wait for the builder's go.
- Before approval, run only what changes nothing outside the working tree:
  build, lint, unit and contract tests, and read-only queries (`what-if`,
  `az ... show` or `list`). Do not deploy, build an image in Azure, write to
  Key Vault, change anything in Teams or Entra, or rebuild the index.
- A `what-if` that needs something deployed earlier in the same unit is the
  first command after approval: the builder runs it, reads it and only then
  deploys.
- Model calls and integration tests cost money: run them only on the builder's go.
- Wait for the builder's go. Commit only after approval, one commit per unit.
  The message is one imperative line in English that starts with the PBI and
  unit: `M0-C04 B: add input check and security filter`.
- After approval, commit first, then tell the builder how to run it: the exact
  commands in order, what each one changes, the result to expect and how to
  undo it. The builder runs them on the committed tree, or tells you to: the
  image tag is the commit, and a dirty tree always builds a new image. A proof
  that needs a deployment is ticked only after that run. A fault found in that
  run is fixed in a second commit of the same unit.
- Work on `main`: no feature branches and no pull requests in M0. The review
  is the builder reading the uncommitted diff. Two exceptions: a second
  session that runs in parallel works in its own worktree on a short branch,
  which goes onto `main` after each approved unit; a trial that may be thrown
  away can live on a throwaway branch.
- Commit messages carry no AI attribution: no `Co-Authored-By` trailer, no
  "Generated with" line, no mention of Claude. The same goes for pull request
  descriptions.
- Every **STOP** in a PBI is also a stop, whatever the size of the unit.
- Check the model at the start of every unit, before doing anything else.
  Each PBI names a model in its front matter (`model: opus` or `model: fable`);
  a unit overrides it with a line `*Model: fable.*` under its heading. Compare
  it with the model this session runs on. If they differ, say so in one line
  ("this unit asks for Fable, this session runs on Opus: switch, or tell me to
  go on") and wait. Never skip the check and never go on silently. Effort is
  high on both.
- Advise a switch to Fable, also in the middle of a unit, when the same problem
  has resisted two attempts, or when Azure, Teams or an SDK behaves differently
  from what the design says. Changes to the solution design itself are made on
  Fable. When the hard part is done, say that the builder can switch back.
- Blocked on rights, quota or a tenant setting: stop and report. Do not build around it.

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
- A script is thin and does one thing: read parameters, call functions from
  `scripts/lib/PolBot.psm1`. `deploy.ps1` only runs the other scripts in order.
- In the module, functions that compute or validate are separate from functions
  that call `az`. One function wraps the `az` call: retry, exit code, one error format.
- Never print a secret value.
- Checks: PSScriptAnalyzer; Pester for the computing and validating functions.

### Pipelines (Azure DevOps YAML)

- Generic to specific: `templates/run-script.yml` is the generic part; a
  pipeline is a few lines on it: a script name and parameters. No rollout
  logic and no inline scripts in YAML; no secrets.
- Add a template only when a second pipeline needs it.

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
