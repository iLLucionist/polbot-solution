/** The recorded search in place of the orchestrator, for fixture mode (backlog M0-C19, unit C). */
import type { LiveViewApi, TraceHandler } from '#lib/api/source.ts';
import {
	fixtureAnswer,
	fixtureGraph,
	fixtureGraphTrace,
	fixtureLinkTrace
} from '#lib/fixtures/sabbatical.ts';

/**
 * Return an API that serves the fixture.
 *
 * Every question replays the same search: both traces go to the handlers before the answer
 * returns, as they arrive on the event stream before the answer of `/v1/chat`.
 */
export function createFixtureApi(): LiveViewApi {
	const handlers = new Set<TraceHandler>();
	return {
		loadGraph: () => Promise.resolve(fixtureGraph),
		onTrace(handler) {
			handlers.add(handler);
			return () => {
				handlers.delete(handler);
			};
		},
		ask() {
			for (const handler of handlers) {
				handler({ name: 'graph', trace: fixtureGraphTrace });
				handler({ name: 'links', trace: fixtureLinkTrace });
			}
			return Promise.resolve(fixtureAnswer);
		}
	};
}
