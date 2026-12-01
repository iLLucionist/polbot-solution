import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test } from 'vitest';

// Colour and measure are tokens (CLAUDE.md, PolChat, "Style"); Tailwind has no switch against
// arbitrary values, so this test catches them
const libDir = join(import.meta.dirname, 'lib');

function filesUnder(dir: string, extensions: readonly string[]): string[] {
	return readdirSync(dir, { recursive: true, withFileTypes: true })
		.filter((entry) => entry.isFile())
		.filter((entry) => extensions.some((extension) => entry.name.endsWith(extension)))
		.map((entry) => join(entry.parentPath, entry.name));
}

function styleBlocks(svelte: string): string[] {
	return Array.from(svelte.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g), (match) => match[1]);
}

function colourLiterals(text: string): string[] {
	const hex = text.match(/#[0-9a-f]{3,8}\b/gi) ?? [];
	const functions =
		text.match(/\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix|light-dark)\(/g) ?? [];
	return [...hex, ...functions];
}

function arbitraryValues(text: string): string[] {
	const values = text.match(/[\w-]+-\[[^\]\s]+\]/g) ?? [];
	const variables = text.match(/[\w-]+-\(--[\w-]+\)/g) ?? [];
	const properties = text.match(/\[[\w-]+:[^\]\s]+\]/g) ?? [];
	return [...values, ...variables, ...properties];
}

function measures(text: string): string[] {
	// Not % and deg: a keyframe, the one thing a style block is for, needs them
	return text.match(/(?<![\w.-])\d*\.?\d+(px|rem|em|ch|vh|vw|dvh|ms|s)\b/g) ?? [];
}

function findings(file: string, find: (text: string) => string[], text: string): string[] {
	return find(text).map((found) => `${file}: ${found}`);
}

test('no file under lib holds a colour or an arbitrary value', () => {
	const files = filesUnder(libDir, ['.ts', '.svelte']);

	const found = files.flatMap((file) => {
		const text = readFileSync(file, 'utf8');
		return [...findings(file, colourLiterals, text), ...findings(file, arbitraryValues, text)];
	});

	expect(found).toEqual([]);
});

test('no style block under lib uses @apply, @reference or a measure', () => {
	const blocks = filesUnder(libDir, ['.svelte']).flatMap((file) =>
		styleBlocks(readFileSync(file, 'utf8')).map((block) => ({ file, block }))
	);

	const found = blocks.flatMap(({ file, block }) => [
		...findings(file, (text) => text.match(/@(apply|reference)\b/g) ?? [], block),
		...findings(file, measures, block)
	]);

	expect(found).toEqual([]);
});
