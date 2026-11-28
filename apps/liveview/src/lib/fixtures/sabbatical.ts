/**
 * A recorded search, made by hand: a small graph around the lease car question, one trace of
 * each kind and an answer. The page plays it in fixture mode; the tests of `lib/core/` and
 * `lib/state/` use it. The IDs follow design §13.8; headings and texts are made up and short.
 * No question text: the seed words are words of the graph.
 */
import type { ChatAnswer } from '#lib/contracts/chat.ts';
import type { Graph, GraphNode } from '#lib/contracts/graph.ts';
import type { GraphTrace, LinkTrace } from '#lib/contracts/search-trace.ts';

function section(id: string, label: string, documentId: string, chunkIds: string[]): GraphNode {
	return { id, kind: 'section', label, document_id: documentId, chunk_ids: chunkIds };
}

function node(id: string, kind: 'document' | 'concept' | 'topic', label: string): GraphNode {
	return { id, kind, label, document_id: null, chunk_ids: [] };
}

/** Three documents, seven sections, one chapter, five concepts and two topics. */
export const fixtureGraph: Graph = {
	nodes: [
		node('mkz-sabbatical', 'document', 'MKZ Sabbaticalregeling'),
		node('mkz-mobiliteit', 'document', 'MKZ Mobiliteitsregeling'),
		node('mkz-cao', 'document', 'MKZ CAO'),
		{ id: 'mkz-cao-h7', kind: 'chapter', label: '7', document_id: 'mkz-cao', chunk_ids: [] },
		section('mkz-sabbatical-s3', 'Artikel 3 Duur', 'mkz-sabbatical', ['mkz-sabbatical-4']),
		section('mkz-sabbatical-s6', 'Artikel 6 Leaseauto en andere voorzieningen', 'mkz-sabbatical', [
			'mkz-sabbatical-8',
			'mkz-sabbatical-9'
		]),
		section('mkz-mobiliteit-s3', 'Artikel 3 Toeslag bij verlof', 'mkz-mobiliteit', [
			'mkz-mobiliteit-5',
			'mkz-mobiliteit-6'
		]),
		section('mkz-mobiliteit-s17', 'Artikel 17 Onbetaald sabbatsverlof', 'mkz-mobiliteit', [
			'mkz-mobiliteit-20'
		]),
		section('mkz-cao-s40', '4.3 Leaseauto', 'mkz-cao', ['mkz-cao-60']),
		section('mkz-cao-s120', '7.12 Ouderschapsverlof', 'mkz-cao', ['mkz-cao-150']),
		section('mkz-cao-s121', '7.13 Onbetaald verlof', 'mkz-cao', ['mkz-cao-152']),
		node('c-sabbatical', 'concept', 'sabbatical'),
		node('c-onbetaald-verlof', 'concept', 'onbetaald verlof'),
		node('c-verlof', 'concept', 'verlof'),
		node('c-ouderschapsverlof', 'concept', 'ouderschapsverlof'),
		node('c-leaseauto', 'concept', 'leaseauto'),
		node('t-verlof', 'topic', 'verlof'),
		node('t-mobiliteit', 'topic', 'mobiliteit')
	],
	edges: [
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

/** The search way `graph`: two seeds, two levels up, six sections pointed at, three chunks chosen. */
export const fixtureGraphTrace: GraphTrace = {
	kind: 'graph',
	seeds: [
		{ concept_id: 'c-sabbatical', word: 'sabbatical' },
		{ concept_id: 'c-leaseauto', word: 'leaseauto' }
	],
	steps: [
		{ concept_id: 'c-onbetaald-verlof', from_id: 'c-sabbatical', edge: 'is_a', level: 1 },
		{ concept_id: 'c-verlof', from_id: 'c-onbetaald-verlof', edge: 'is_a', level: 2 }
	],
	sections: [
		{ section_id: 'mkz-sabbatical-s3', concept_ids: ['c-sabbatical'] },
		{ section_id: 'mkz-mobiliteit-s17', concept_ids: ['c-sabbatical'] },
		{ section_id: 'mkz-sabbatical-s6', concept_ids: ['c-leaseauto'] },
		{ section_id: 'mkz-cao-s40', concept_ids: ['c-leaseauto'] },
		{ section_id: 'mkz-cao-s121', concept_ids: ['c-onbetaald-verlof'] },
		{ section_id: 'mkz-mobiliteit-s3', concept_ids: ['c-onbetaald-verlof'] }
	],
	chosen_chunk_ids: ['mkz-sabbatical-8', 'mkz-mobiliteit-20', 'mkz-sabbatical-4']
};

/** The step from hits: four hits, one sibling and one reference, both chosen. */
export const fixtureLinkTrace: LinkTrace = {
	kind: 'links',
	hit_chunk_ids: ['mkz-sabbatical-8', 'mkz-mobiliteit-20', 'mkz-sabbatical-4', 'mkz-cao-60'],
	candidates: [
		{ chunk_id: 'mkz-sabbatical-9', hit_chunk_id: 'mkz-sabbatical-8', link: 'siblings' },
		{ chunk_id: 'mkz-cao-152', hit_chunk_id: 'mkz-sabbatical-4', link: 'refers_to' }
	],
	chosen_chunk_ids: ['mkz-sabbatical-9', 'mkz-cao-152']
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
