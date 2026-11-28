import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { expect, test } from 'vitest';

// Run after `yarn run build`: what SvelteKit 3 writes for a SPA under /liveview (CLAUDE.md)
const buildDir = join(import.meta.dirname, '..', 'build');
const indexFile = join(buildDir, 'index.html');

function referencedFiles(html: string): string[] {
	const attributes = [...html.matchAll(/(?:src|href)="([^"]+)"/g)].map((match) => match[1]);
	const imports = [...html.matchAll(/import\("([^"]+)"\)/g)].map((match) => match[1]);
	return [...attributes, ...imports];
}

function filesUnder(dir: string): string[] {
	return readdirSync(dir, { recursive: true, withFileTypes: true })
		.filter((entry) => entry.isFile())
		.map((entry) => relative(buildDir, join(entry.parentPath, entry.name)));
}

test('the build has an index page', () => {
	const exists = existsSync(indexFile);

	expect(exists).toBe(true);
});

test('every script and stylesheet of the index page resolves under /liveview/_app/', () => {
	const html = readFileSync(indexFile, 'utf8');

	const references = referencedFiles(html);

	expect(references.length).toBeGreaterThan(0);
	for (const reference of references) {
		expect(reference).toMatch(/^\/liveview\/_app\//);
		expect(existsSync(join(buildDir, reference.replace(/^\/liveview\//, '')))).toBe(true);
	}
});

test('no file lies outside the index page and _app', () => {
	const files = filesUnder(buildDir);

	const outside = files.filter((file) => file !== 'index.html' && !file.startsWith('_app/'));

	expect(outside).toEqual([]);
});
