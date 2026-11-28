/**
 * The one place that picks where the page's data comes from: the orchestrator, or the
 * recorded search in fixture mode (`vite build --mode fixture`). The rest of the page only
 * sees `LiveViewApi`.
 */
import type { ChatAnswer } from '#lib/contracts/chat.ts';
import type { Graph } from '#lib/contracts/graph.ts';
import type { TraceMessage } from '#lib/contracts/search-trace.ts';
import * as httpApi from '#lib/api/http-api.ts';

/** Called with every trace that arrives, in the message that names its kind. */
export type TraceHandler = (message: TraceMessage) => void;

/** What the page asks of the outside world. */
export interface LiveViewApi {
	/** Return the graph, read once. */
	loadGraph(): Promise<Graph>;
	/** Call `handler` with every trace from now on; the returned function stops it. */
	onTrace(handler: TraceHandler): () => void;
	/** Send a question and return the answer of the turn. */
	ask(question: string): Promise<ChatAnswer>;
}

/**
 * Return the API of this build.
 *
 * Vite replaces `import.meta.env.MODE` at build time, so a normal build holds no fixture.
 */
export async function openApi(): Promise<LiveViewApi> {
	if (import.meta.env.MODE === 'fixture') {
		const { createFixtureApi } = await import('#lib/api/fixture-api.ts');
		return createFixtureApi();
	}
	return httpApi;
}
