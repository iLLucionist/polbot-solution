/** Every address the page calls, built in one place from the base path (design §4.3). */
import { resolve } from '$app/paths';

/** What the page talks to: the graph, the event stream and the question. */
export type Endpoint = 'graph' | 'events' | 'chat';

/**
 * Return the address of an endpoint on the page's own origin.
 *
 * The graph and the events lie under the base path; `/v1/chat` lies at the root of the
 * orchestrator, outside it.
 *
 * @param base - The base path, with or without a trailing slash, such as `/liveview/`.
 */
export function address(base: string, endpoint: Endpoint): string {
	const root = base.endsWith('/') ? base.slice(0, -1) : base;
	if (endpoint === 'chat') {
		return '/v1/chat';
	}
	return `${root}/api/${endpoint}`;
}

/**
 * Return the base path of the built page, such as `/liveview/`.
 *
 * `resolve()` accepts only routes of the app, so the base comes from `resolve('')` and the
 * paths outside the routes are joined by `address`.
 */
export function liveViewBase(): string {
	return resolve('');
}
