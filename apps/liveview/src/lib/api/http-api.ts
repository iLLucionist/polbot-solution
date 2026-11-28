/**
 * The page's I/O against the orchestrator: the graph, the event stream and `/v1/chat`
 * (design §4.3). Only addresses of the page's own origin, from `address`.
 */
import { address, liveViewBase } from '#lib/api/addresses.ts';
import type { TraceHandler } from '#lib/api/source.ts';
import type { ChatAnswer } from '#lib/contracts/chat.ts';
import type { Graph } from '#lib/contracts/graph.ts';
import type { GraphTrace, LinkTrace } from '#lib/contracts/search-trace.ts';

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
	listenForTraces(source, handler);
	return () => source.close();
}

/**
 * Call `handler` with every message named `graph` or `links` that `source` receives.
 *
 * The route names each message after its trace (design §4.3, "Wat de routes sturen"). An
 * unnamed message arrives as `message`, which is not listened to: it is not a trace.
 */
export function listenForTraces(source: EventTarget, handler: TraceHandler): void {
	source.addEventListener('graph', (event) => {
		if (event instanceof MessageEvent) {
			handler({ name: 'graph', trace: JSON.parse(String(event.data)) as GraphTrace });
		}
	});
	source.addEventListener('links', (event) => {
		if (event instanceof MessageEvent) {
			handler({ name: 'links', trace: JSON.parse(String(event.data)) as LinkTrace });
		}
	});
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
