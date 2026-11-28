/**
 * The page's I/O against the orchestrator: the graph, the event stream and `/v1/chat`
 * (design §4.3). Only addresses of the page's own origin, from `address`.
 */
import { address, liveViewBase } from '#lib/api/addresses.ts';
import type { TraceHandler } from '#lib/api/source.ts';
import type { ChatAnswer } from '#lib/contracts/chat.ts';
import type { Graph } from '#lib/contracts/graph.ts';
import type { SearchTrace } from '#lib/contracts/search-trace.ts';

/**
 * Return the graph from `/liveview/api/graph`.
 *
 * @throws An `Error` with the HTTP status when the orchestrator does not answer 200.
 */
export async function loadGraph(): Promise<Graph> {
	const response = await fetch(address(liveViewBase(), 'graph'));
	if (!response.ok) {
		throw new Error(`graph request failed with HTTP ${response.status}`);
	}
	return (await response.json()) as Graph;
}

/**
 * Call `handler` with every trace on `/liveview/api/events`; the returned function closes it.
 *
 * The browser reconnects an `EventSource` by itself after a dropped connection.
 */
export function onTrace(handler: TraceHandler): () => void {
	const source = new EventSource(address(liveViewBase(), 'events'));
	source.onmessage = (event: MessageEvent<string>) => {
		handler(JSON.parse(event.data) as SearchTrace);
	};
	return () => source.close();
}

/**
 * Send the question to `/v1/chat` and return the answer of the turn.
 *
 * @throws An `Error` with the HTTP status when the orchestrator does not answer 200.
 */
export async function ask(question: string): Promise<ChatAnswer> {
	const response = await fetch(address(liveViewBase(), 'chat'), {
		method: 'POST',
		headers: { 'content-type': 'application/json' },
		body: JSON.stringify({ question })
	});
	if (!response.ok) {
		throw new Error(`chat request failed with HTTP ${response.status}`);
	}
	return (await response.json()) as ChatAnswer;
}
