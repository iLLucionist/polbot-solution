import { expect, test } from 'vitest';

import { sectionOfChunk, viewLinks } from '#lib/core/graph-index.ts';
import { fixtureGraph } from '#lib/fixtures/sabbatical.ts';

test('every chunk maps to its section', () => {
	const sections = sectionOfChunk(fixtureGraph);

	expect(sections.size).toBe(9);
	expect(sections.get('mkz-sabbatical-9')).toBe('mkz-sabbatical-s6');
	expect(sections.get('mkz-cao-152')).toBe('mkz-cao-s121');
});

test('every section and chapter links to its document', () => {
	const links = viewLinks(fixtureGraph);

	const toDocument = links.filter((link) => link.kind === 'in_document');
	expect(toDocument).toHaveLength(8);
	expect(toDocument).toContainEqual({
		source: 'mkz-cao-h7',
		target: 'mkz-cao',
		kind: 'in_document'
	});
});

test('every edge of the graph is drawn', () => {
	const links = viewLinks(fixtureGraph);

	expect(links).toEqual(expect.arrayContaining([...fixtureGraph.edges]));
});
