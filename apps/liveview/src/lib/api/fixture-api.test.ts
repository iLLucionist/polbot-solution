import { expect, test } from 'vitest';

import { createFixtureApi } from '#lib/api/fixture-api.ts';
import type { SearchTrace } from '#lib/contracts/search-trace.ts';

test('a question sends both traces before the answer', async () => {
	const api = createFixtureApi();
	const kinds: string[] = [];
	api.onTrace((trace: SearchTrace) => kinds.push(trace.kind));

	const answer = await api.ask('any');

	expect(kinds).toEqual(['graph', 'links']);
	expect(answer.outcome).toBe('answered');
});

test('a stopped handler gets no trace', async () => {
	const api = createFixtureApi();
	const kinds: string[] = [];
	const stop = api.onTrace((trace: SearchTrace) => kinds.push(trace.kind));
	stop();

	await api.ask('any');

	expect(kinds).toEqual([]);
});
