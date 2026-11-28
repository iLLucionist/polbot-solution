import { expect, test } from 'vitest';

import type { TraceMessage } from '#lib/contracts/search-trace.ts';
import { createLiveView } from '#lib/state/live-view.svelte.ts';
import {
	fixtureAnswer,
	fixtureGraph,
	fixtureGraphTrace,
	fixtureLinkTrace
} from '#lib/fixtures/sabbatical.ts';

const graphMessage: TraceMessage = { name: 'graph', trace: fixtureGraphTrace };
const linkMessage: TraceMessage = { name: 'links', trace: fixtureLinkTrace };

function withGraph() {
	const view = createLiveView();
	view.setGraph(fixtureGraph);
	return view;
}

function tickTimes(view: ReturnType<typeof createLiveView>, times: number): void {
	for (let tick = 0; tick < times; tick += 1) {
		view.tick();
	}
}

test('a trace starts at its first frame', () => {
	const view = withGraph();

	view.receive(graphMessage, false);

	expect(view.frame?.step).toBe('seeds');
});

test('a tick moves to the next frame', () => {
	const view = withGraph();
	view.receive(graphMessage, false);

	view.tick();

	expect(view.frame?.step).toBe('broader');
});

test('the last frame stays when the trace has ended', () => {
	const view = withGraph();
	view.receive(graphMessage, false);

	tickTimes(view, 10);

	expect(view.frame?.step).toBe('end');
});

test('a second trace waits until the first has ended', () => {
	const view = withGraph();
	view.receive(graphMessage, false);

	view.receive(linkMessage, false);
	const during = view.frame?.step;
	tickTimes(view, 4);
	const atEnd = view.frame?.step;
	view.tick();

	expect(during).toBe('seeds');
	expect(atEnd).toBe('end');
	expect(view.frame?.step).toBe('hits');
});

test('a trace after an ended one starts at once', () => {
	const view = withGraph();
	view.receive(graphMessage, false);
	tickTimes(view, 4);

	view.receive(linkMessage, false);

	expect(view.frame?.step).toBe('hits');
});

test('reduced motion shows the end frame at once', () => {
	const view = withGraph();

	view.receive(graphMessage, true);

	expect(view.frame?.step).toBe('end');
	expect(view.frame?.fetched).toContain('mkz-sabbatical-s6');
});

test('a trace before the graph is ignored', () => {
	const view = createLiveView();

	view.receive(graphMessage, false);

	expect(view.frame).toBeNull();
});

test('asking clears the previous answer', () => {
	const view = withGraph();
	view.showAnswer(fixtureAnswer);

	view.startQuestion();

	expect(view.answer).toBeNull();
	expect(view.asking).toBe(true);
});

test('an answer ends the asking', () => {
	const view = withGraph();
	view.startQuestion();

	view.showAnswer(fixtureAnswer);

	expect(view.asking).toBe(false);
	expect(view.answer?.turn_id).toBe('fixture-turn');
});

test('a failed question ends the asking', () => {
	const view = withGraph();
	view.startQuestion();

	view.failQuestion();

	expect(view.asking).toBe(false);
	expect(view.failed).toBe(true);
});
