import { expect, test } from 'vitest';

import type { GraphTrace, LinkTrace } from '#lib/contracts/search-trace.ts';
import { traceFrames } from '#lib/core/frames.ts';
import { sectionOfChunk } from '#lib/core/graph-index.ts';
import { fixtureGraph, fixtureGraphTrace, fixtureLinkTrace } from '#lib/fixtures/sabbatical.ts';

const sections = sectionOfChunk(fixtureGraph);

test('seeds light first', () => {
	const frames = traceFrames(fixtureGraphTrace, sections);

	expect(frames[0]).toEqual({
		step: 'seeds',
		lit: ['c-sabbatical', 'c-leaseauto'],
		fetched: [],
		edges: []
	});
});

test('a step lights only what the trace names', () => {
	const frames = traceFrames(fixtureGraphTrace, sections);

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
		'c-verlof',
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

test('chosen sections stay lit at the end', () => {
	const frames = traceFrames(fixtureGraphTrace, sections);

	const end = frames[frames.length - 1];
	expect(end.step).toBe('end');
	expect(end.fetched).toEqual(['mkz-sabbatical-s6', 'mkz-mobiliteit-s17', 'mkz-sabbatical-s3']);
	expect(end.lit).toEqual(expect.arrayContaining([...end.fetched]));
	expect(end.edges).toEqual([]);
});

test('a trace without steps gives the seeds and the end', () => {
	const trace: GraphTrace = {
		kind: 'graph',
		seeds: [{ concept_id: 'c-sabbatical', word: 'sabbatical' }],
		steps: [],
		sections: [],
		chosen_chunk_ids: []
	};

	const frames = traceFrames(trace, sections);

	expect(frames).toEqual([
		{ step: 'seeds', lit: ['c-sabbatical'], fetched: [], edges: [] },
		{ step: 'end', lit: ['c-sabbatical'], fetched: [], edges: [] }
	]);
});

test('hits light first, then what came along', () => {
	const frames = traceFrames(fixtureLinkTrace, sections);

	expect(frames.map((frame) => frame.step)).toEqual(['hits', 'candidates', 'end']);
	expect(frames[0].lit).toEqual([
		'mkz-sabbatical-s6',
		'mkz-mobiliteit-s17',
		'mkz-sabbatical-s3',
		'mkz-cao-s40'
	]);
	expect(frames[1].lit).toContain('mkz-cao-s121');
});

test('a sibling draws no edge', () => {
	const frames = traceFrames(fixtureLinkTrace, sections);

	expect(frames[1].edges).toEqual([
		{ source: 'mkz-sabbatical-s3', target: 'mkz-cao-s121', kind: 'refers_to' }
	]);
});

test('the end rings the hits and the chosen candidates', () => {
	const frames = traceFrames(fixtureLinkTrace, sections);

	expect(frames[2].fetched).toEqual([
		'mkz-sabbatical-s6',
		'mkz-mobiliteit-s17',
		'mkz-sabbatical-s3',
		'mkz-cao-s40',
		'mkz-cao-s121'
	]);
});

test('a chunk outside the graph lights nothing', () => {
	const trace: LinkTrace = {
		kind: 'links',
		hit_chunk_ids: ['unknown-1'],
		candidates: [{ chunk_id: 'unknown-2', hit_chunk_id: 'unknown-1', link: 'refers_to' }],
		chosen_chunk_ids: ['unknown-2']
	};

	const frames = traceFrames(trace, sections);

	expect(frames).toEqual([
		{ step: 'hits', lit: [], fetched: [], edges: [] },
		{ step: 'end', lit: [], fetched: [], edges: [] }
	]);
});
