import { expect, test } from 'vitest';

import { documentOf, sectionOfChunk } from '#lib/core/graph-index.ts';
import { fixtureGraph } from '#lib/fixtures/sabbatical.ts';

test('every chunk maps to its section', () => {
	const sections = sectionOfChunk(fixtureGraph);

	expect(sections.size).toBe(9);
	expect(sections.get('mkz-sabbatical-9')).toBe('mkz-sabbatical-s6');
	expect(sections.get('mkz-cao-152')).toBe('mkz-cao-s121');
});

test('a section finds its document through its chapter', () => {
	const documents = documentOf(fixtureGraph);

	expect(documents.get('mkz-cao-s121')).toBe('mkz-cao');
});

test('a section without a chapter finds its document directly', () => {
	const documents = documentOf(fixtureGraph);

	expect(documents.get('mkz-sabbatical-s3')).toBe('mkz-sabbatical');
});

test('a chapter finds its document', () => {
	const documents = documentOf(fixtureGraph);

	expect(documents.get('mkz-cao-h7')).toBe('mkz-cao');
});

test('a concept has no document', () => {
	const documents = documentOf(fixtureGraph);

	expect(documents.has('c-sabbatical')).toBe(false);
});
