/**
 * The two traces of a search, one named message each on `/liveview/api/events`
 * (design §5.8, "De trace"; §4.3, "Wat de routes sturen").
 *
 * Written by hand after `polbot_contracts/search_trace.py`. IDs and kinds only: no question
 * and no answer text. A trace carries no kind of its own: the name of its message says which
 * trace it is.
 */
import type { EdgeKind } from '#lib/contracts/graph.ts';

/** A concept found in the question, with the label or synonym of the graph that found it. */
export interface Seed {
	readonly concept: string;
	readonly word: string;
}

/** One concept reached from `origin` over one edge, `level` steps from a seed. */
export interface Step {
	readonly level: number;
	readonly origin: string;
	readonly reached: string;
	readonly edge: EdgeKind;
}

/** A section the graph pointed at, with the concepts and seeds it was reached from. */
export interface PointedSection {
	readonly section: string;
	readonly concepts: readonly string[];
	readonly seeds: readonly string[];
}

/** The trace of the search way `graph`. */
export interface GraphTrace {
	readonly seeds: readonly Seed[];
	readonly steps: readonly Step[];
	/** The concepts left out because they hang on too many sections. */
	readonly skipped: readonly string[];
	readonly sections: readonly PointedSection[];
	/** Chunk IDs Search chose, in its order. */
	readonly chosen: readonly string[];
}

/** The link a hit can be followed along (design §5.8, `hitLinks`). */
export type LinkKind = 'siblings' | 'refers_to';

/**
 * One candidate a hit pointed at, and the link it went along.
 *
 * `through` is the node the link passed: the section of the hit for `siblings`, the section
 * or chapter its section refers to for `refers_to`.
 */
export interface Link {
	/** Chunk ID of the hit. */
	readonly hit: string;
	/** Chunk ID of the candidate. */
	readonly candidate: string;
	readonly kind: LinkKind;
	readonly through: string;
}

/**
 * The trace of the step from hits.
 *
 * `hits` is in design §5.8 (v0.52) and reaches `polbot_contracts` with C18 unit B.
 */
export interface LinkTrace {
	/** Chunk IDs of the first `topK` hits the step looked at, in their order. */
	readonly hits: readonly string[];
	readonly links: readonly Link[];
	/** Chunk IDs Search chose, in its order. */
	readonly chosen: readonly string[];
}

/** One message of the event stream: its name, `graph` or `links`, and its data, the trace. */
export type TraceMessage =
	| { readonly name: 'graph'; readonly trace: GraphTrace }
	| { readonly name: 'links'; readonly trace: LinkTrace };
