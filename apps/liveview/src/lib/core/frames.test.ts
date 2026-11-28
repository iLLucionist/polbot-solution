import { expect, test } from 'vitest';

import type { TraceMessage } from '#lib/contracts/search-trace.ts';
import { traceFrames } from '#lib/core/frames.ts';
import { sectionOfChunk } from '#lib/core/graph-index.ts';
import { fixtureGraph, fixtureGraphTrace, fixtureLinkTrace } from '#lib/fixtures/sabbatical.ts';

const sections = sectionOfChunk(fixtureGraph);
const graphMessage: TraceMessage = { name: 'graph', trace: fixtureGraphTrace };
const linkMessage: TraceMessage = { name: 'links', trace: fixtureLinkTrace };

const hitSections = [
	'mkz-sabbatical-s6',
	'mkz-mobiliteit-s17',
	'mkz-sabbatical-s3',
	'mkz-mobiliteit-s3',
	'mkz-cao-s40'
];

test('seeds light first', () => {
	const frames = traceFrames(graphMessage, sections);

	expect(frames[0]).toEqual({
		step: 'seeds',
		lit: ['c-sabbatical', 'c-leaseauto'],
		skipped: [],
		fetched: [],
		edges: []
	});
});

test('a step lights only what the trace names', () => {
	const frames = traceFrames(graphMessage, sections);

	expect(frames.map((frame) => frame.step)).toEqual([
		'seeds',
		'broader',
		'broader',
		'pointed',
		'end'
	]);
	expect(frames[1].lit).toEqual(['c-sabbatical', 'c-leaseauto', 'c-onbetaald-verlof']);
	expect(frames[1].edges).toEqual([
		{ source: 'c-sabbatical', target: 'c-onbetaald-verlof', kind: 'is_a' }
	]);
	expect(frames[3].lit).toEqual([
		'c-sabbatical',
		'c-leaseauto',
		'c-onbetaald-verlof',
		'mkz-sabbatical-s3',
		'mkz-mobiliteit-s17',
		'mkz-sabbatical-s6',
		'mkz-cao-s40',
		'mkz-cao-s121',
		'mkz-mobiliteit-s3'
	]);
	expect(frames[3].edges).toContainEqual({
		source: 'c-onbetaald-verlof',
		target: 'mkz-cao-s121',
		kind: 'about'
	});
});

test('a skipped concept is shown as skipped, not lit', () => {
	const frames = traceFrames(graphMessage, sections);

	expect(frames[1].skipped).toEqual([]);
	expect(frames[2].skipped).toEqual(['c-verlof']);
	expect(frames[2].edges).toEqual([
		{ source: 'c-onbetaald-verlof', target: 'c-verlof', kind: 'is_a' }
	]);
	expect(frames.every((frame) => !frame.lit.includes('c-verlof'))).toBe(true);
	expect(frames[frames.length - 1].skipped).toEqual(['c-verlof']);
});

test('chosen sections stay lit at the end', () => {
	const frames = traceFrames(graphMessage, sections);

	const end = frames[frames.length - 1];
	expect(end.step).toBe('end');
	expect(end.fetched).toEqual(['mkz-sabbatical-s6', 'mkz-mobiliteit-s17', 'mkz-sabbatical-s3']);
	expect(end.lit).toEqual(expect.arrayContaining([...end.fetched]));
	expect(end.edges).toEqual([]);
});

test('a trace without steps gives the seeds and the end', () => {
	const message: TraceMessage = {
		name: 'graph',
		trace: {
			seeds: [{ concept: 'c-sabbatical', word: 'sabbatical' }],
			steps: [],
			skipped: [],
			sections: [],
			chosen: []
		}
	};

	const frames = traceFrames(message, sections);

	expect(frames).toEqual([
		{ step: 'seeds', lit: ['c-sabbatical'], skipped: [], fetched: [], edges: [] },
		{ step: 'end', lit: ['c-sabbatical'], skipped: [], fetched: [], edges: [] }
	]);
});

test('the hits light before what came along', () => {
	const frames = traceFrames(linkMessage, sections);

	expect(frames.map((frame) => frame.step)).toEqual(['hits', 'candidates', 'end']);
	expect(frames[0].lit).toEqual(hitSections);
	expect(frames[1].lit).toEqual([...hitSections, 'mkz-cao-s121', 'mkz-cao-h7', 'mkz-cao-s120']);
});

test('a sibling draws no edge', () => {
	const frames = traceFrames(linkMessage, sections);

	expect(frames[1].edges).not.toContainEqual(
		expect.objectContaining({ source: 'mkz-sabbatical-s6' })
	);
});

test('a reference to a section travels to that section', () => {
	const frames = traceFrames(linkMessage, sections);

	expect(frames[1].edges).toContainEqual({
		source: 'mkz-sabbatical-s3',
		target: 'mkz-cao-s121',
		kind: 'refers_to'
	});
	expect(frames[1].edges).not.toContainEqual(
		expect.objectContaining({ source: 'mkz-cao-s121', kind: 'part_of' })
	);
});

test('a reference to a chapter travels through the chapter to its section', () => {
	const frames = traceFrames(linkMessage, sections);

	expect(frames[1].edges).toContainEqual({
		source: 'mkz-mobiliteit-s3',
		target: 'mkz-cao-h7',
		kind: 'refers_to'
	});
	expect(frames[1].edges).toContainEqual({
		source: 'mkz-cao-s120',
		target: 'mkz-cao-h7',
		kind: 'part_of',
		reversed: true
	});
});

test('the end rings the hits and the chosen candidates', () => {
	const frames = traceFrames(linkMessage, sections);

	expect(frames[2].fetched).toEqual([...hitSections, 'mkz-cao-s121']);
});

test('a chunk outside the graph lights nothing', () => {
	const message: TraceMessage = {
		name: 'links',
		trace: { hits: ['unknown-1'], links: [], chosen: ['unknown-2'] }
	};

	const frames = traceFrames(message, sections);

	expect(frames).toEqual([
		{ step: 'hits', lit: [], skipped: [], fetched: [], edges: [] },
		{ step: 'end', lit: [], skipped: [], fetched: [], edges: [] }
	]);
});
