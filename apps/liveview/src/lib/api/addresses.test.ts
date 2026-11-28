import { expect, test } from 'vitest';

import { address, liveViewBase } from '#lib/api/addresses.ts';

test('graph and events lie under the base path', () => {
	const base = '/liveview';

	const graph = address(base, 'graph');
	const events = address(base, 'events');

	expect(graph).toBe('/liveview/api/graph');
	expect(events).toBe('/liveview/api/events');
});

test('a trailing slash on the base path gives the same address', () => {
	const base = '/liveview/';

	const graph = address(base, 'graph');

	expect(graph).toBe('/liveview/api/graph');
});

test('the question goes to the root of the orchestrator', () => {
	const base = '/liveview';

	const chat = address(base, 'chat');

	expect(chat).toBe('/v1/chat');
});

test('the base path is the one of the build config', () => {
	const base = liveViewBase();

	expect(base).toBe('/liveview/');
});
