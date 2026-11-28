<!-- @component
Draws the answer of the question asked, with its sources, or that it is on its way or failed.
-->
<script lang="ts">
	import type { ChatAnswer } from '#lib/contracts/chat.ts';

	let { answer, asking, failed }: { answer: ChatAnswer | null; asking: boolean; failed: boolean } =
		$props();
</script>

<section class="answer" aria-live="polite">
	{#if asking}
		<p class="muted">PolBot zoekt en schrijft…</p>
	{:else if failed}
		<p class="muted">De vraag kon niet worden gesteld. Draait de orchestrator?</p>
	{:else if answer !== null}
		{#if answer.outcome !== 'answered'}
			<p class="muted">Uitkomst: {answer.outcome}</p>
		{/if}
		<p class="text">{answer.answer}</p>
		{#if answer.citations.length > 0}
			<ol class="sources">
				{#each answer.citations as citation (citation.number)}
					<li value={citation.number}>
						<!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- a source is a document outside the app -->
						<a href={citation.url} target="_blank" rel="noreferrer">{citation.title}</a>
						{#if citation.section !== null}<span class="muted">, {citation.section}</span>{/if}
					</li>
				{/each}
			</ol>
		{/if}
	{/if}
</section>

<style>
	.answer {
		max-width: 60rem;
	}

	.text {
		margin: 0 0 var(--space-3);
		white-space: pre-line;
	}

	.sources {
		margin: 0;
		padding-left: var(--space-4);
		font-size: 0.875rem;
	}

	.muted {
		color: var(--colour-muted);
	}

	a {
		color: var(--colour-section);
	}
</style>
