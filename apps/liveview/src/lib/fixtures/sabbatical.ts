/**
 * A recorded search, made by hand: a small graph around the lease car question, one trace of
 * each kind and an answer. The page plays it in fixture mode; the tests of `lib/core/` and
 * `lib/state/` use it. The IDs and the `part_of` edges follow C18 unit A (design §13.8);
 * headings and texts are made up and short. No question text: the seed words are words of the
 * graph.
 */
import type { ChatAnswer } from '#lib/contracts/chat.ts';
import type { Graph, GraphNode } from '#lib/contracts/graph.ts';
import type { GraphTrace, LinkTrace } from '#lib/contracts/search-trace.ts';

function section(id: string, label: string, number: string, chunkIds: string[]): GraphNode {
	return { id, kind: 'section', label, number, aliases: [], chunk_ids: chunkIds };
}

function node(
	id: string,
	kind: 'document' | 'chapter' | 'concept' | 'topic',
	label: string,
	number: string | null = null
): GraphNode {
	return { id, kind, label, number, aliases: [], chunk_ids: [] };
}

/** Three documents, two chapters, seven sections, five concepts and two topics. */
export const fixtureGraph: Graph = {
	nodes: [
		node('mkz-sabbatical', 'document', 'MKZ Sabbaticalregeling'),
		node('mkz-mobiliteit', 'document', 'MKZ Mobiliteitsregeling'),
		node('mkz-cao', 'document', 'MKZ CAO'),
		node('mkz-cao-h4', 'chapter', '4', '4'),
		node('mkz-cao-h7', 'chapter', '7', '7'),
		section('mkz-sabbatical-s3', 'Artikel 3 Duur', '3', ['mkz-sabbatical-4']),
		section('mkz-sabbatical-s6', 'Artikel 6 Leaseauto en andere voorzieningen', '6', [
			'mkz-sabbatical-8',
			'mkz-sabbatical-9'
		]),
		section('mkz-mobiliteit-s3', 'Artikel 3 Toeslag bij verlof', '3', [
			'mkz-mobiliteit-5',
			'mkz-mobiliteit-6'
		]),
		section('mkz-mobiliteit-s17', 'Artikel 17 Onbetaald sabbatsverlof', '17', [
			'mkz-mobiliteit-20'
		]),
		section('mkz-cao-s40', '4.3 Leaseauto', '4.3', ['mkz-cao-60']),
		section('mkz-cao-s120', '7.12 Ouderschapsverlof', '7.12', ['mkz-cao-150']),
		section('mkz-cao-s121', '7.13 Onbetaald verlof', '7.13', ['mkz-cao-152']),
		node('c-sabbatical', 'concept', 'sabbatical'),
		node('c-onbetaald-verlof', 'concept', 'onbetaald verlof'),
		node('c-verlof', 'concept', 'verlof'),
		node('c-ouderschapsverlof', 'concept', 'ouderschapsverlof'),
		node('c-leaseauto', 'concept', 'leaseauto'),
		node('t-verlof', 'topic', 'verlof'),
		node('t-mobiliteit', 'topic', 'mobiliteit')
	],
	edges: [
		{ source: 'mkz-sabbatical-s3', target: 'mkz-sabbatical', kind: 'part_of' },
		{ source: 'mkz-sabbatical-s6', target: 'mkz-sabbatical', kind: 'part_of' },
		{ source: 'mkz-mobiliteit-s3', target: 'mkz-mobiliteit', kind: 'part_of' },
		{ source: 'mkz-mobiliteit-s17', target: 'mkz-mobiliteit', kind: 'part_of' },
		{ source: 'mkz-cao-h4', target: 'mkz-cao', kind: 'part_of' },
		{ source: 'mkz-cao-s40', target: 'mkz-cao-h4', kind: 'part_of' },
		{ source: 'mkz-cao-h7', target: 'mkz-cao', kind: 'part_of' },
		{ source: 'mkz-cao-s120', target: 'mkz-cao-h7', kind: 'part_of' },
		{ source: 'mkz-cao-s121', target: 'mkz-cao-h7', kind: 'part_of' },
		{ source: 'mkz-sabbatical-s6', target: 'mkz-mobiliteit-s17', kind: 'refers_to' },
		{ source: 'mkz-sabbatical-s3', target: 'mkz-cao-s121', kind: 'refers_to' },
		{ source: 'mkz-mobiliteit-s3', target: 'mkz-cao-h7', kind: 'refers_to' },
		{ source: 'mkz-mobiliteit-s17', target: 'mkz-cao', kind: 'refers_to' },
		{ source: 'c-sabbatical', target: 'mkz-sabbatical-s3', kind: 'about' },
		{ source: 'c-sabbatical', target: 'mkz-mobiliteit-s17', kind: 'about' },
		{ source: 'c-onbetaald-verlof', target: 'mkz-cao-s121', kind: 'about' },
		{ source: 'c-onbetaald-verlof', target: 'mkz-mobiliteit-s3', kind: 'about' },
		{ source: 'c-leaseauto', target: 'mkz-sabbatical-s6', kind: 'about' },
		{ source: 'c-leaseauto', target: 'mkz-cao-s40', kind: 'about' },
		{ source: 'c-ouderschapsverlof', target: 'mkz-cao-s120', kind: 'about' },
		{ source: 'c-sabbatical', target: 'c-onbetaald-verlof', kind: 'is_a' },
		{ source: 'c-onbetaald-verlof', target: 'c-verlof', kind: 'is_a' },
		{ source: 'c-ouderschapsverlof', target: 'c-verlof', kind: 'is_a' },
		{ source: 'c-sabbatical', target: 't-verlof', kind: 'in_topic' },
		{ source: 'c-onbetaald-verlof', target: 't-verlof', kind: 'in_topic' },
		{ source: 'c-verlof', target: 't-verlof', kind: 'in_topic' },
		{ source: 'c-ouderschapsverlof', target: 't-verlof', kind: 'in_topic' },
		{ source: 'c-leaseauto', target: 't-mobiliteit', kind: 'in_topic' }
	]
};

/**
 * The search way `graph`: two seeds, two levels up, the broadest concept skipped, six sections
 * pointed at and three chunks chosen.
 */
export const fixtureGraphTrace: GraphTrace = {
	seeds: [
		{ concept: 'c-sabbatical', word: 'sabbatical' },
		{ concept: 'c-leaseauto', word: 'leaseauto' }
	],
	steps: [
		{ level: 1, origin: 'c-sabbatical', reached: 'c-onbetaald-verlof', edge: 'is_a' },
		{ level: 2, origin: 'c-onbetaald-verlof', reached: 'c-verlof', edge: 'is_a' }
	],
	skipped: ['c-verlof'],
	sections: [
		{ section: 'mkz-sabbatical-s3', concepts: ['c-sabbatical'], seeds: ['c-sabbatical'] },
		{ section: 'mkz-mobiliteit-s17', concepts: ['c-sabbatical'], seeds: ['c-sabbatical'] },
		{ section: 'mkz-sabbatical-s6', concepts: ['c-leaseauto'], seeds: ['c-leaseauto'] },
		{ section: 'mkz-cao-s40', concepts: ['c-leaseauto'], seeds: ['c-leaseauto'] },
		{ section: 'mkz-cao-s121', concepts: ['c-onbetaald-verlof'], seeds: ['c-sabbatical'] },
		{ section: 'mkz-mobiliteit-s3', concepts: ['c-onbetaald-verlof'], seeds: ['c-sabbatical'] }
	],
	chosen: ['mkz-sabbatical-8', 'mkz-mobiliteit-20', 'mkz-sabbatical-4']
};

/**
 * The step from hits: five hits, of which one brought nothing; a sibling, a reference to a
 * section and a reference to a chapter; two candidates chosen.
 */
export const fixtureLinkTrace: LinkTrace = {
	hits: [
		'mkz-sabbatical-8',
		'mkz-mobiliteit-20',
		'mkz-sabbatical-4',
		'mkz-mobiliteit-5',
		'mkz-cao-60'
	],
	links: [
		{
			hit: 'mkz-sabbatical-8',
			candidate: 'mkz-sabbatical-9',
			kind: 'siblings',
			through: 'mkz-sabbatical-s6'
		},
		{
			hit: 'mkz-sabbatical-4',
			candidate: 'mkz-cao-152',
			kind: 'refers_to',
			through: 'mkz-cao-s121'
		},
		{
			hit: 'mkz-mobiliteit-5',
			candidate: 'mkz-cao-150',
			kind: 'refers_to',
			through: 'mkz-cao-h7'
		}
	],
	chosen: ['mkz-sabbatical-9', 'mkz-cao-152']
};

/** A made-up answer with two sources, as `/v1/chat` would send it. */
export const fixtureAnswer: ChatAnswer = {
	answer:
		'Je houdt je leaseauto tijdens een sabbatical tot drie maanden [1]. ' +
		'Bij onbetaald sabbatsverlof van langer dan drie maanden lever je hem in [2].',
	citations: [
		{
			number: 1,
			title: 'MKZ Sabbaticalregeling',
			section: 'Artikel 6 Leaseauto en andere voorzieningen',
			page: null,
			content: 'Verzonnen tekst voor de fixture.',
			url: '#'
		},
		{
			number: 2,
			title: 'MKZ Mobiliteitsregeling',
			section: 'Artikel 17 Onbetaald sabbatsverlof',
			page: null,
			content: 'Verzonnen tekst voor de fixture.',
			url: '#'
		}
	],
	follow_up_questions: [],
	outcome: 'answered',
	outcome_reason: null,
	turn_id: 'fixture-turn'
};
