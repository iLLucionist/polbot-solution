import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { expect, test } from 'vitest';

// The builder's second point (CLAUDE.md, PolChat): no file imports, directly or through others,
// a file that imports it
const srcDir = import.meta.dirname;
const libDir = join(srcDir, 'lib');

function sourceFiles(dir: string): string[] {
	return readdirSync(dir, { recursive: true, withFileTypes: true })
		.filter((entry) => entry.isFile() && /\.(ts|svelte)$/.test(entry.name))
		.map((entry) => join(entry.parentPath, entry.name));
}

function importsOf(file: string, text: string): string[] {
	const specifiers = Array.from(
		text.matchAll(/(?:from|import)\s*\(?\s*['"]([^'"]+)['"]/g),
		(match) => match[1]
	);
	return specifiers
		.filter((specifier) => specifier.startsWith('#lib/') || specifier.startsWith('.'))
		.map((specifier) =>
			specifier.startsWith('#lib/')
				? join(libDir, specifier.slice('#lib/'.length))
				: resolve(dirname(file), specifier)
		);
}

function findCycle(graph: ReadonlyMap<string, readonly string[]>): string[] {
	const done = new Set<string>();

	// Depth first; a file met again while it is still on the path closes a cycle
	function visit(file: string, path: readonly string[]): string[] {
		if (path.includes(file)) {
			return [...path.slice(path.indexOf(file)), file];
		}
		if (done.has(file)) {
			return [];
		}
		const next = [...path, file];
		const cycle = (graph.get(file) ?? [])
			.map((target) => visit(target, next))
			.find((c) => c.length);
		done.add(file);
		return cycle ?? [];
	}

	return [...graph.keys()].map((file) => visit(file, [])).find((cycle) => cycle.length) ?? [];
}

test('no file under src is part of an import cycle', () => {
	const files = sourceFiles(srcDir);
	const graph = new Map(files.map((file) => [file, importsOf(file, readFileSync(file, 'utf8'))]));

	const cycle = findCycle(graph);

	expect(cycle).toEqual([]);
});
