/**
 * From a trace to the frames the page plays, one per step (design §4.3, "Wat je ziet").
 *
 * Every trace plays on its own and starts dark. Nodes stay lit once lit; the edges of a
 * frame are the ones travelled in that step. A concept the graph search skipped shows as
 * skipped from the step that reached it, never as lit. The last frame rings the sections
 * whose chunks Search chose or hit.
 */
import type { EdgeKind } from '#lib/contracts/graph.ts';
import type {
	GraphTrace,
	Link,
	LinkTrace,
	Step,
	TraceMessage
} from '#lib/contracts/search-trace.ts';

/** What a frame shows, in the order of a search. */
export type FrameStep = 'seeds' | 'broader' | 'pointed' | 'hits' | 'candidates' | 'end';

/** An edge of the graph travelled in a step. */
export interface LitEdge {
	readonly source: string;
	readonly target: string;
	readonly kind: EdgeKind;
	/** True when the step went from `target` to `source`, against the direction of the edge. */
	readonly reversed?: boolean;
}

/** One picture of the playback. */
export interface Frame {
	readonly step: FrameStep;
	/** Node IDs lit so far. */
	readonly lit: readonly string[];
	/** Concept IDs reached so far but skipped for hanging on too many sections. */
	readonly skipped: readonly string[];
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

/** Return the frames of one message; `sectionOfChunk` maps a chunk to its section node. */
export function traceFrames(
	message: TraceMessage,
	sectionOfChunk: ReadonlyMap<string, string>
): readonly Frame[] {
	return message.name === 'graph'
		? graphTraceFrames(message.trace, sectionOfChunk)
		: linkTraceFrames(message.trace, sectionOfChunk);
}

function graphTraceFrames(
	trace: GraphTrace,
	sectionOfChunk: ReadonlyMap<string, string>
): readonly Frame[] {
	// Seeds, then one stage per level, then the sections the concepts point at
	const seeds: Stage = {
		step: 'seeds',
		nodes: trace.seeds.map((seed) => seed.concept),
		edges: []
	};
	const broader = byLevel(trace.steps).map((steps): Stage => ({
		step: 'broader',
		nodes: steps.map((step) => step.reached),
		edges: steps.map((step) => ({ source: step.origin, target: step.reached, kind: step.edge }))
	}));
	const pointed: Stage = {
		step: 'pointed',
		nodes: trace.sections.map((pointedSection) => pointedSection.section),
		edges: trace.sections.flatMap((pointedSection) =>
			pointedSection.concepts.map((concept): LitEdge => ({
				source: concept,
				target: pointedSection.section,
				kind: 'about'
			}))
		)
	};

	const stages = [seeds, ...broader, ...nonEmpty(pointed)];
	return framesOf(stages, sectionsOf(trace.chosen, sectionOfChunk), trace.skipped);
}

function linkTraceFrames(
	trace: LinkTrace,
	sectionOfChunk: ReadonlyMap<string, string>
): readonly Frame[] {
	// The sections of the hits, then what came along with them and the node each link passed
	const hitSections = sectionsOf(trace.hits, sectionOfChunk);
	const hits: Stage = { step: 'hits', nodes: hitSections, edges: [] };
	const candidates: Stage = {
		step: 'candidates',
		nodes: unique([
			...trace.links.map((link) => link.through),
			...sectionsOf(
				trace.links.map((link) => link.candidate),
				sectionOfChunk
			)
		]),
		edges: trace.links.flatMap((link) => linkEdges(link, sectionOfChunk))
	};

	const fetched = unique([...hitSections, ...sectionsOf(trace.chosen, sectionOfChunk)]);
	return framesOf([hits, ...nonEmpty(candidates)], fetched, []);
}

/**
 * Return the edges of the graph one link travelled.
 *
 * A sibling stays in its section and travels none. A reference runs from the section of the
 * hit to `through`; when `through` is a chapter, the step goes on into the candidate's section
 * over its `part_of` edge (design §13.8), from the chapter to the section: against the edge.
 */
function linkEdges(link: Link, sectionOfChunk: ReadonlyMap<string, string>): readonly LitEdge[] {
	const hitSection = sectionOfChunk.get(link.hit);
	const candidateSection = sectionOfChunk.get(link.candidate);
	if (link.kind === 'siblings' || hitSection === undefined || candidateSection === undefined) {
		return [];
	}
	const reference: LitEdge = { source: hitSection, target: link.through, kind: 'refers_to' };
	const intoChapter: LitEdge = {
		source: candidateSection,
		target: link.through,
		kind: 'part_of',
		reversed: true
	};
	return candidateSection === link.through ? [reference] : [reference, intoChapter];
}

/**
 * Return one frame per stage with the nodes so far, and the end frame with `fetched`.
 *
 * A node in `skipped` goes to the skipped nodes of a frame instead of the lit ones.
 */
function framesOf(
	stages: readonly Stage[],
	fetched: readonly string[],
	skipped: readonly string[]
): readonly Frame[] {
	const frames: Frame[] = [];
	let reached: readonly string[] = [];
	for (const stage of stages) {
		reached = unique([...reached, ...stage.nodes]);
		const lit = reached.filter((id) => !skipped.includes(id));
		const skippedSoFar = reached.filter((id) => skipped.includes(id));
		frames.push({ step: stage.step, lit, skipped: skippedSoFar, fetched: [], edges: stage.edges });
	}
	const last = frames[frames.length - 1];
	const end: Frame = {
		step: 'end',
		lit: unique([...last.lit, ...fetched]),
		skipped: last.skipped,
		fetched,
		edges: []
	};
	return [...frames, end];
}

/** Return the steps grouped per level, lowest level first. */
function byLevel(steps: readonly Step[]): readonly (readonly Step[])[] {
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
