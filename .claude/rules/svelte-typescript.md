---
paths:
  - "apps/liveview/**/*"
  - "apps/polchat/**/*"
---

### Svelte and TypeScript

There are two frontends: the live view (`apps/liveview/`, design §4.3) and
PolChat (`apps/polchat/`, epic PolChat in the backlog; the design does not
hold it yet). Each is an app of its own with its own tool chain; they share no
code. The style rules above hold in both: plain functions, composition, about
40 lines per function, no clever constructs, no leftovers, names from the
design.

#### Both apps

Tooling:

- Yarn 4, run in the folder of an app, never in the repository root. Each app
  commits its release in `.yarn/releases/`, named by `yarnPath` in
  `.yarnrc.yml`, which also sets `nodeLinker: node-modules` (SvelteKit writes
  `$app/tsconfig` into `node_modules`), `defaultSemverRangePrefix: ""` and
  `enableTelemetry: false`. `packageManager` in `package.json` names the same
  version. No npm, pnpm or Bun, no global packages.
- `yarn install --immutable` installs from `yarn.lock`, which is committed.
  `yarn add <pkg>` only after the builder approved the package; a new package,
  also a dev dependency, needs that approval, like a Python one.
- Node is pinned in the app's `.nvmrc` and in `engines` of its `package.json`.
- Run scripts as `yarn run <script>`: `check` is a built-in of Yarn 1.

SvelteKit 3, not 2:

- Before writing code that uses a Svelte or SvelteKit API, read its page at
  svelte.dev; the SvelteKit 3 migration guide lists what changed. Nothing from
  memory of SvelteKit 2 or Svelte 4: no `svelte.config.js`, `$lib`,
  `$app/stores`, `$app/environment`, `base` from `$app/paths`, `export let`,
  `on:click`, `$:` or `<slot>`.
- Built to static files with `@sveltejs/adapter-static` in SPA mode:
  `ssr = false` in the root `+layout.ts`, `fallback: 'index.html'`, base path
  `/liveview` or `/polchat`. All config lives in the `sveltekit()` plugin in
  `vite.config.ts`. `tsconfig.json` extends `$app/tsconfig`.
- Imports from `src/lib` use `#lib/…` with the file extension
  (`#lib/core/frames.ts`).
- No file name with a `server` or `remote` segment and no folder named
  `server`: SvelteKit 3 treats them as server-only or remote modules.

Svelte 5:

- Runes only: `$state`, `$state.raw`, `$derived`, `$effect`, `$props`. No
  `svelte/store`, no state library.
- Shared state lives in `.svelte.ts` modules in `lib/state/`. A module exports
  an object or functions, never a `$state` variable that is reassigned.
- Data that comes in (from the orchestrator, from a recorded file) is held in
  `$state.raw` and replaced as a whole, never changed in place.
- `$derived` for anything computed from state. `$effect` only to talk to
  something outside Svelte, never to copy one state into another.

Structure, the same split as in Python:

- `routes/`: composes; it holds no logic of its own.
- `lib/contracts/`: types only; a type the orchestrator has is written by hand
  after `polbot_contracts`.
- `lib/core/`: pure functions on plain, readonly data. No DOM, no fetch, no
  clock, no runes; time comes in as an argument.
- `lib/api/`: all I/O. One function builds every address from the base path;
  no other file types an address. Only addresses of the page's own origin.
- `lib/state/`: the state of the page.
- `lib/components/`: components that only draw.

Components and code:

- One component per file. Props in, callbacks out (`onselect`). No component
  fetches or imports from `lib/api/` or `lib/state/`.
- TypeScript strict. No `any`, no `@ts-ignore`; a cast with `as` only where
  JSON comes in, in `lib/api/`. `const` and readonly data; a function returns
  a new value and does not change its arguments. A `function` declaration for
  an exported function, an arrow function for a callback.
- With reduced motion asked by the browser, the end state shows at once.
- Comments: each module starts with a `/** … */` comment that says what it
  holds; each exported function and type has a TSDoc comment whose first line
  says what it does; `@param` and `@returns` only for what the types do not
  show. Each component starts with `<!-- @component … -->` saying what it
  draws. The paragraph rule above holds.
- The console carries IDs and outcomes, never question or answer text. The
  page holds no token or key.

Tests:

- Vitest, no network. A test runs in the Node environment, in the Vitest
  project `unit`, and sits next to its module: `*.test.ts`, or
  `*.svelte.test.ts` where it uses runes. The name is the behaviour:
  `test('seeds light first', …)`.
- `lib/core/`: every function. `lib/state/`: every change of a state.
  `lib/api/`: the function that builds the addresses, with the app's base
  path.
- What depends on SvelteKit 3 is proven by a test, not by reading: the build
  check (`yarn run test:build`, after `yarn run build`) reads `build/` and
  asserts that `index.html` exists, that every script and stylesheet in it
  resolves under `<base path>/_app/`, and that no file lies outside those.
- What only shows in the browser is checked by hand and recorded in the PBI.

Checks, in the folder of the app: `yarn run check` (svelte-check),
`yarn run lint` (ESLint and `prettier --check`), `yarn run test`,
`yarn run build` and `yarn run test:build`.

#### The live view

- `routes/+page.svelte`: the one route; it only composes.
- `lib/contracts/` holds the types of the graph and the trace; `lib/core/`
  turns a trace into frames; `lib/api/` reads the graph and the event stream
  and sends the question to `/v1/chat`; `lib/state/` is one module with the
  graph, the current trace and the playback.
- A component is under about 150 lines with markup and style.
- `GraphCanvas.svelte` is the only file that knows the 3D library. It mounts
  the renderer with an attachment (`{@attach}`) whose cleanup disposes of it,
  because a WebGL context leaks otherwise. It hands the library a copy of the
  graph: the library writes positions into the objects it gets.
- No UI kit, no CSS framework: the scoped `<style>` of each component and one
  `src/app.css` with CSS custom properties for colour and spacing. One fixed
  dark theme.
- Tests: `lib/state/` every change of the playback. No component tests; the
  base path of the address and the build check is `/liveview`.

#### PolChat

The look and the parts are `docs/ui/` in `polbot-design`: the style guide, the
mock-up, and the components with their props, callbacks and snippets.

The layers of `src`. An arrow means "may import"; a file may also import files
of its own folder, but a section's folder never imports another section's.

```text
src/
  app.css                tailwind, the style, the tokens handed to Tailwind
  themes/<style>.css     every token of one style, light and dark
  routes/                the composition root                  → lib
  lib/
    contracts/           types only                            → nothing
    core/                pure functions on readonly data       → contracts
    api/                 all I/O; where data comes from        → contracts, core
    auth/                the port of the sign-in, its adapters → contracts
    state/               one module per section, and the shell → contracts, core
    ui/                  the base: generic, knows no PolBot    → nothing of lib
    components/app/      what joins the sections               → ui, contracts
    components/account/  the sign-in and the account           → ui, contracts
    components/<section>/  the components of one section       → ui, contracts, core
```

- `routes/` is the composition root, as `create_app` is in Python.
  `+layout.svelte` makes the adapters and each state module once, draws what
  every section shares, and hands the state to the pages through one typed
  context (`createContext`). The page of a section composes its header,
  content and footer in a `Pane`. Only a file in `routes/` sets or reads
  context.
- What two sections both draw goes to `lib/ui/` (generic) or
  `lib/components/app/`.

Data goes down as props and comes up as callbacks (the builder's first
point):

- A component gets everything it draws as props and reports what the user
  does through callbacks. It never imports `api/`, `auth/` or `state/`, and
  never reads context.
- Two-way binding (`$bindable`) only in `lib/ui/`, for a control that owns a
  value (an input, an open dialog, the drawer). A component of a section gets
  a prop and reports through a callback, so the state module is the one owner.
- A component draws and decides nothing. What shows for a state, an outcome or
  a kind is a pure function in `lib/core/` that returns one shape; the
  component draws that shape.
- Text the user reads comes in as a prop, from the page's settings; no
  component holds text of ours.
- *Test:* ESLint, with the built-in rules `no-restricted-imports` and
  `no-restricted-syntax`, fails on an import against the arrows above, on
  `$bindable` outside `lib/ui/` and on context outside `routes/`.

No import cycle (the builder's second point):

- No file imports, directly or through others, a file that imports it.
- *Test:* `no file under src is part of an import cycle`, a Vitest test of our
  own that reads the imports of every `.ts` and `.svelte` file under `src` and
  fails on the first cycle, naming its files. No package.

Composition:

- Content comes in as snippets (`children` and named ones, typed `Snippet`),
  never as a flag per case. A component that would need a third flag is two
  components.
- One state module per section in `lib/state/`, and `shell.svelte.ts` for the
  shell. Each is made by a function that gets its dependencies
  (`createShellState(storage)`); no module holds an instance.
- A behaviour is an attachment made by a function (`autogrow(maxHeight)`); it
  returns its cleanup.
- A base component with variants takes its classes from the one variants
  function in `lib/ui/variants.ts`; no class string is built by hand.
- A base component is under about 60 lines; any other component (of a
  section, `app/` or `account/`) under about 100.

Style:

- Tailwind CSS 4 through `@tailwindcss/vite`, before `sveltekit()` in the
  plugins. `src/app.css` imports Tailwind and the style, switches off
  Tailwind's default theme (`--*: initial`) and hands every token to Tailwind
  in `@theme inline`, because a token refers to a variable of the style. So
  only utilities made from our tokens exist.
- A style is one file in `src/themes/` that gives every token a value for
  light and for dark, with `light-dark()`. The layout sets `data-mode` on the
  root element; `app.css` turns it into `color-scheme`, because Tailwind's
  Lightning CSS rewrites `light-dark()` so that only a `color-scheme` in a CSS
  rule switches it. No class changes with the mode, so no `dark:` variant.
- Utilities in the markup: no literal colour, no arbitrary value (`[…]`, or
  `(…)` around a variable), no `@apply`. A scoped `<style>` only for what a
  utility does not cover well (a keyframe, a pseudo-element), in plain CSS
  with no value but `var(--…)` of a token, and no `@apply` or `@reference`:
  Tailwind processes such a block apart, and its own advice is plain CSS
  variables there.

Tests, next to those of both apps:

- A component test next to each component: `*.component.test.ts`, in a Vitest
  project `component` of its own with `environment: 'jsdom'` and, under
  Vitest, `resolve.conditions: ['browser']` (svelte.dev, "Testing").
  `*.svelte.test.ts` stays in the project `unit`. `@testing-library/svelte`
  renders the component and finds what a user sees by its role and name.
- A component test asserts what a user can see or do: what is drawn for each
  shape of the props, each callback, the keyboard. A component that takes a
  snippet, a binding or context is tested through a small wrapper component
  next to its test. No snapshot of markup, no test of a class name.
- `no file under lib holds a colour or an arbitrary value`, also in a
  `<style>` block, and every token
  reaches the contrast of its kind on its ground, light and dark (4.5 to 1 for
  text, 3 to 1 for an icon, a focus ring or a graph colour).
- `yarn run test` runs the projects `unit` and `component`; the base path of
  the address and the build check is `/polchat`.
