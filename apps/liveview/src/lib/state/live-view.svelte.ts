/**
 * The state of the page: the graph, the playback of the traces and the question asked.
 *
 * The page creates one with `createLiveView()`. The graph, the frames and the answer come
 * from outside and are held in `$state.raw`: replaced as a whole, never changed in place.
 */
import type { ChatAnswer } from '#lib/contracts/chat.ts';
import type { Graph } from '#lib/contracts/graph.ts';
import type { TraceMessage } from '#lib/contracts/search-trace.ts';
import { traceFrames, type Frame } from '#lib/core/frames.ts';
import { sectionOfChunk } from '#lib/core/graph-index.ts';

/** The state of the page and the changes it allows. */
export interface LiveView {
	readonly graph: Graph | null;
	/** The frame on screen; null before the first trace. */
	readonly frame: Frame | null;
	readonly answer: ChatAnswer | null;
	readonly asking: boolean;
	readonly failed: boolean;
	setGraph(graph: Graph): void;
	/** Queue the frames of a message; with `reducedMotion` show its end frame at once. */
	receive(message: TraceMessage, reducedMotion: boolean): void;
	/** Go to the next frame, or to the next queued trace once this one has ended. */
	tick(): void;
	startQuestion(): void;
	showAnswer(answer: ChatAnswer): void;
	failQuestion(): void;
}

/** Return a new, empty state of the page. */
export function createLiveView(): LiveView {
	let graph = $state.raw<Graph | null>(null);
	let frames = $state.raw<readonly Frame[]>([]);
	let index = $state(0);
	let queued = $state.raw<readonly (readonly Frame[])[]>([]);
	let answer = $state.raw<ChatAnswer | null>(null);
	let asking = $state(false);
	let failed = $state(false);
	const playing = $derived(index < frames.length - 1);

	return {
		get graph() {
			return graph;
		},
		get frame() {
			return frames[index] ?? null;
		},
		get answer() {
			return answer;
		},
		get asking() {
			return asking;
		},
		get failed() {
			return failed;
		},
		setGraph(next) {
			graph = next;
		},
		receive(message, reducedMotion) {
			// Without the graph a trace has nothing to light
			if (graph === null) {
				return;
			}
			const next = traceFrames(message, sectionOfChunk(graph));
			if (reducedMotion) {
				frames = next.slice(-1);
				index = 0;
				queued = [];
			} else if (playing) {
				queued = [...queued, next];
			} else {
				frames = next;
				index = 0;
			}
		},
		tick() {
			if (playing) {
				index += 1;
			} else if (queued.length > 0) {
				frames = queued[0];
				queued = queued.slice(1);
				index = 0;
			}
		},
		startQuestion() {
			asking = true;
			failed = false;
			answer = null;
		},
		showAnswer(next) {
			answer = next;
			asking = false;
		},
		failQuestion() {
			asking = false;
			failed = true;
		}
	};
}
