/**
 * The two traces of a search, one message each on `/liveview/api/events` (design §5.8, "De trace").
 *
 * Provisional: written by hand before `polbot_contracts/search_trace.py` of C18 unit A
 * exists. IDs and kinds only: no question and no answer text.
 */

/** A concept the search starts from, with the graph word that found it in the question. */
export interface Seed {
	readonly concept_id: string;
	readonly word: string;
}

/** A broader concept reached from `from_id` over `is_a`, `level` steps up from a seed. */
export interface ConceptStep {
	readonly concept_id: string;
	readonly from_id: string;
	readonly edge: 'is_a';
	readonly level: number;
}

/** A section the graph pointed at, with the concepts whose `about` edge reached it. */
export interface PointedSection {
	readonly section_id: string;
	readonly concept_ids: readonly string[];
}

/** The trace of the search way `graph`. */
export interface GraphTrace {
	readonly kind: 'graph';
	readonly seeds: readonly Seed[];
	readonly steps: readonly ConceptStep[];
	readonly sections: readonly PointedSection[];
	/** The chunks Search chose from the pointed sections, in its order. */
	readonly chosen_chunk_ids: readonly string[];
}

/** The kind of link that pointed from a hit at a candidate (design §5.8, `hitLinks`). */
export type HitLink = 'siblings' | 'refers_to';

/** A candidate chunk, with the hit it came from and the link it came along. */
export interface LinkCandidate {
	readonly chunk_id: string;
	readonly hit_chunk_id: string;
	readonly link: HitLink;
}

/** The trace of the step from hits. */
export interface LinkTrace {
	readonly kind: 'links';
	/** The first `topK` hits the step started from. */
	readonly hit_chunk_ids: readonly string[];
	readonly candidates: readonly LinkCandidate[];
	/** The candidates Search chose, in its order. */
	readonly chosen_chunk_ids: readonly string[];
}

/** One message of the event stream. */
export type SearchTrace = GraphTrace | LinkTrace;
