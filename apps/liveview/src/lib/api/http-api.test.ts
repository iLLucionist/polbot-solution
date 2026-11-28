import { expect, test } from 'vitest';

import { listenForTraces } from '#lib/api/http-api.ts';
import type { TraceMessage } from '#lib/contracts/search-trace.ts';
import { fixtureGraphTrace, fixtureLinkTrace } from '#lib/fixtures/sabbatical.ts';

function listened(): { source: EventTarget; messages: TraceMessage[] } {
	const source = new EventTarget();
	const messages: TraceMessage[] = [];
	listenForTraces(source, (message) => messages.push(message));
	return { source, messages };
}

test('a named message is a trace of that kind', () => {
	const { source, messages } = listened();

	source.dispatchEvent(new MessageEvent('graph', { data: JSON.stringify(fixtureGraphTrace) }));
	source.dispatchEvent(new MessageEvent('links', { data: JSON.stringify(fixtureLinkTrace) }));

	expect(messages).toEqual([
		{ name: 'graph', trace: fixtureGraphTrace },
		{ name: 'links', trace: fixtureLinkTrace }
	]);
});

test('an unnamed message is not a trace', () => {
	const { source, messages } = listened();

	source.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(fixtureGraphTrace) }));

	expect(messages).toEqual([]);
});
