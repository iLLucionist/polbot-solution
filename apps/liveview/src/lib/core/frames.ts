/**
 * From a trace to the frames the page plays, one per step (design §4.3, "Wat je ziet").
 *
 * Every trace plays on its own and starts dark. Nodes stay lit once lit; the edges of a
 * frame are the ones travelled in that step. The last frame rings the sections whose
 * chunks Search chose.
 */
import type { EdgeKind } from '#lib/contracts/graph.ts';
import type {
	ConceptStep,
	GraphTrace,
	LinkTrace,
	SearchTrace
} from '#lib/contracts/search-trace.ts';

/** What a frame shows, in the order of a search. */
export type FrameStep = 'seeds' | 'broader' | 'pointed' | 'hits' | 'candidates' | 'end';

/** An edge travelled in a step. */
export interface LitEdge {
	readonly source: string;
	readonly target: string;
	readonly kind: EdgeKind;
}

/** One picture of the playback. */
export interface Frame {
	readonly step: FrameStep;
	/** Node IDs lit so far. */
	readonly lit: readonly string[];
	/** Section IDs whose chunks Search chose or hit; only in the last frame. */
	readonly fetched: readonly string[];
	readonly edges: readonly LitEdge[];
}

/** The nodes and edges one step adds. */
interface Stage {
	readonly step: FrameStep;
	readonly nodes: readonly string[];
	readonly edges: readonly LitEdge[];
}

/** Return the frames of a trace; `sectionOfChunk` maps a chunk to its section node. */
export function traceFrames(
	trace: SearchTrace,
	sectionOfChunk: ReadonlyMap<string, string>
): readonly Frame[] {
	return trace.kind === 'graph'
		? graphTraceFrames(trace, sectionOfChunk)
		: linkTraceFrames(trace, sectionOfChunk);
}

function graphTraceFrames(
	trace: GraphTrace,
	sectionOfChunk: ReadonlyMap<string, string>
): readonly Frame[] {
	// Seeds, then one stage per level up, then the sections the concepts point at
	const seeds: Stage = {
		step: 'seeds',
		nodes: trace.seeds.map((seed) => seed.concept_id),
		edges: []
	};
	const broader = byLevel(trace.steps).map((steps): Stage => ({
		step: 'broader',
		nodes: steps.map((step) => step.concept_id),
		edges: steps.map((step) => ({ source: step.from_id, target: step.concept_id, kind: 'is_a' }))
	}));
	const pointed: Stage = {
		step: 'pointed',
		nodes: trace.sections.map((section) => section.section_id),
		edges: trace.sections.flatMap((section) =>
			section.concept_ids.map((conceptId): LitEdge => ({
				source: conceptId,
				target: section.section_id,
				kind: 'about'
			}))
		)
	};

	const stages = [seeds, ...broader, ...nonEmpty(pointed)];
	return framesOf(stages, sectionsOf(trace.chosen_chunk_ids, sectionOfChunk));
}

function linkTraceFrames(
	trace: LinkTrace,
	sectionOfChunk: ReadonlyMap<string, string>
): readonly Frame[] {
	// The hits, then what came along with them; a sibling stays in its section and draws no edge
	const hitSections = sectionsOf(trace.hit_chunk_ids, sectionOfChunk);
	const hits: Stage = { step: 'hits', nodes: hitSections, edges: [] };
	const candidates: Stage = {
		step: 'candidates',
		nodes: sectionsOf(
			trace.candidates.map((candidate) => candidate.chunk_id),
			sectionOfChunk
		),
		edges: trace.candidates.flatMap((candidate): LitEdge[] => {
			const source = sectionOfChunk.get(candidate.hit_chunk_id);
			const target = sectionOfChunk.get(candidate.chunk_id);
			const drawn = source !== undefined && target !== undefined && source !== target;
			return drawn ? [{ source, target, kind: 'refers_to' }] : [];
		})
	};

	const fetched = unique([...hitSections, ...sectionsOf(trace.chosen_chunk_ids, sectionOfChunk)]);
	return framesOf([hits, ...nonEmpty(candidates)], fetched);
}

/** Return one frame per stage with the lit nodes so far, and the end frame with `fetched`. */
function framesOf(stages: readonly Stage[], fetched: readonly string[]): readonly Frame[] {
	const frames: Frame[] = [];
	let lit: readonly string[] = [];
	for (const stage of stages) {
		lit = unique([...lit, ...stage.nodes]);
		frames.push({ step: stage.step, lit, fetched: [], edges: stage.edges });
	}
	const end: Frame = { step: 'end', lit: unique([...lit, ...fetched]), fetched, edges: [] };
	return [...frames, end];
}

/** Return the steps grouped per level, lowest level first. */
function byLevel(steps: readonly ConceptStep[]): readonly (readonly ConceptStep[])[] {
	const levels = unique(steps.map((step) => step.level)).toSorted((a, b) => a - b);
	return levels.map((level) => steps.filter((step) => step.level === level));
}

/** Return the sections of the chunks, once each; a chunk the graph does not know is left out. */
function sectionsOf(
	chunkIds: readonly string[],
	sectionOfChunk: ReadonlyMap<string, string>
): readonly string[] {
	return unique(
		chunkIds.flatMap((chunkId) => {
			const section = sectionOfChunk.get(chunkId);
			return section === undefined ? [] : [section];
		})
	);
}

function nonEmpty(stage: Stage): readonly Stage[] {
	return stage.nodes.length === 0 ? [] : [stage];
}

function unique<T>(values: readonly T[]): readonly T[] {
	return [...new Set(values)];
}
