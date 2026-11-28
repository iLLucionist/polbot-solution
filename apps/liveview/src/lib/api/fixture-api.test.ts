import { expect, test } from 'vitest';

import { createFixtureApi } from '#lib/api/fixture-api.ts';
import type { TraceMessage } from '#lib/contracts/search-trace.ts';

test('a question sends both traces before the answer', async () => {
	const api = createFixtureApi();
	const kinds: string[] = [];
	api.onTrace((message: TraceMessage) => kinds.push(message.name));

	const answer = await api.ask('any');

	expect(kinds).toEqual(['graph', 'links']);
	expect(answer.outcome).toBe('answered');
});

test('a stopped handler gets no trace', async () => {
	const api = createFixtureApi();
	const kinds: string[] = [];
	const stop = api.onTrace((message: TraceMessage) => kinds.push(message.name));
	stop();

	await api.ask('any');

	expect(kinds).toEqual([]);
});
