// ESLint for PolChat: the config of the live view, plus the layers of src/lib (CLAUDE.md, PolChat).
import js from '@eslint/js';
import prettier from 'eslint-config-prettier';
import svelte from 'eslint-plugin-svelte';
import { defineConfig, includeIgnoreFile } from 'eslint/config';
import globals from 'globals';
import path from 'node:path';
import ts from 'typescript-eslint';

const gitignorePath = path.resolve(import.meta.dirname, '.gitignore');

// Which folders of src/lib a folder may import; its own folder it imports by './'.
// A later entry wins for the files it matches, so app and account come after the sections.
/** @type {readonly { files: string, allowed: readonly string[] }[]} */
const layers = [
	{ files: 'src/lib/contracts/**', allowed: [] },
	{ files: 'src/lib/core/**', allowed: ['contracts'] },
	{ files: 'src/lib/api/**', allowed: ['contracts', 'core'] },
	{ files: 'src/lib/auth/**', allowed: ['contracts'] },
	{ files: 'src/lib/state/**', allowed: ['contracts', 'core'] },
	{ files: 'src/lib/ui/**', allowed: [] },
	{ files: 'src/lib/components/**', allowed: ['ui', 'contracts', 'core'] },
	{ files: 'src/lib/components/{app,account}/**', allowed: ['ui', 'contracts'] }
];

/**
 * Makes the import rule of one folder: #lib/ only for the folders it may import, never '../'.
 *
 * @param {{ files: string, allowed: readonly string[] }} layer
 * @returns {import('eslint').Linter.Config}
 */
function layerRule({ files, allowed }) {
	// A regex, not a gitignore pattern: in a gitignore pattern '#' starts a comment
	const others = allowed.length > 0 ? `(?!(${allowed.join('|')})/)` : '';
	const message = `This folder may import from lib only: ${allowed.join(', ') || 'nothing'}.`;
	const patterns = [
		{ regex: `^#lib/${others}`, message },
		{ regex: '(^|/)\\.\\./', message: 'Import another folder by #lib/.' }
	];
	return { files: [files], rules: { 'no-restricted-imports': ['error', { patterns }] } };
}

// The namespace form too: import * as svelte would reach svelte.getContext
const contextOutsideRoutes = {
	selector:
		"ImportDeclaration[source.value='svelte'] :matches(ImportSpecifier[imported.name=/^(createContext|setContext|getContext|hasContext|getAllContexts)$/], ImportNamespaceSpecifier)",
	message: 'Only a file in routes/ sets or reads context.'
};
const bindableOutsideUi = {
	selector: "CallExpression[callee.name='$bindable']",
	message: 'Two-way binding only in lib/ui/; a component reports through a callback.'
};

export default defineConfig(
	// .gitignore keeps the Yarn release in Git; it is not our code to lint
	includeIgnoreFile(gitignorePath),
	{ ignores: ['.yarn/'] },
	js.configs.recommended,
	ts.configs.recommendedTypeChecked,
	svelte.configs.recommended,
	prettier,
	svelte.configs.prettier,
	{
		languageOptions: {
			parserOptions: { projectService: true },
			globals: { ...globals.browser, ...globals.node }
		},
		rules: {
			// typescript-eslint advises against no-undef in TypeScript projects: the compiler checks it
			'no-undef': 'off'
		}
	},
	{
		files: ['**/*.svelte', '**/*.svelte.ts'],
		languageOptions: {
			parserOptions: {
				projectService: true,
				extraFileExtensions: ['.svelte'],
				parser: ts.parser
			}
		}
	},
	...layers.map(layerRule),
	{
		files: ['src/lib/**'],
		rules: { 'no-restricted-syntax': ['error', contextOutsideRoutes, bindableOutsideUi] }
	},
	{ files: ['src/lib/ui/**'], rules: { 'no-restricted-syntax': ['error', contextOutsideRoutes] } }
);
