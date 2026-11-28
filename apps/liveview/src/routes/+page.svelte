<!-- @component
The live view: the graph in 3D that plays the trace of every search, the question field and the
answer below it (design §4.3). It only composes.
-->
<script lang="ts">
	import '../app.css';

	import { prefersReducedMotion } from 'svelte/motion';

	import { openApi } from '#lib/api/source.ts';
	import AnswerPanel from '#lib/components/AnswerPanel.svelte';
	import GraphCanvas from '#lib/components/GraphCanvas.svelte';
	import Legend from '#lib/components/Legend.svelte';
	import QuestionBox from '#lib/components/QuestionBox.svelte';
	import StepCaption from '#lib/components/StepCaption.svelte';
	import { createLiveView } from '#lib/state/live-view.svelte.ts';

	const view = createLiveView();
	const apiReady = openApi();

	// Read the graph once and play every trace that arrives
	$effect(() => {
		const stopping = apiReady.then((api) => {
			api.loadGraph().then(
				(graph) => view.setGraph(graph),
				(error: unknown) => console.error('liveview: graph not loaded', error)
			);
			return api.onTrace((message) => view.receive(message, prefersReducedMotion.current));
		});
		return () => void stopping.then((stop) => stop());
	});

	// About one second per step (design §4.3)
	$effect(() => {
		const timer = setInterval(() => view.tick(), 1000);
		return () => clearInterval(timer);
	});

	async function ask(question: string): Promise<void> {
		view.startQuestion();
		try {
			const answer = await (await apiReady).ask(question);
			view.showAnswer(answer);
			console.info('liveview: turn', answer.turn_id, answer.outcome);
		} catch (error: unknown) {
			view.failQuestion();
			console.error('liveview: question failed', error);
		}
	}
</script>

<svelte:head>
	<title>PolBot live view</title>
</svelte:head>

<main>
	<header>
		<h1>Zo zoekt PolBot</h1>
		<Legend />
	</header>
	<div class="stage">
		{#if view.graph !== null}
			<GraphCanvas graph={view.graph} frame={view.frame} />
		{:else}
			<p class="loading">De graph wordt geladen…</p>
		{/if}
	</div>
	<StepCaption step={view.frame?.step ?? null} />
	<QuestionBox asking={view.asking} onask={(question: string) => void ask(question)} />
	<AnswerPanel answer={view.answer} asking={view.asking} failed={view.failed} />
</main>

<style>
	main {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		padding: var(--space-3) var(--space-4) var(--space-4);
	}

	header {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: var(--space-2) var(--space-4);
	}

	h1 {
		margin: 0;
		font-size: 1.25rem;
	}

	.stage {
		height: 65vh;
		overflow: hidden;
		border: 1px solid var(--colour-border);
		border-radius: var(--radius);
	}

	.loading {
		padding: var(--space-3);
		color: var(--colour-muted);
	}
</style>
