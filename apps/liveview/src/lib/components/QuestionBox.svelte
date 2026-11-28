<!-- @component
Draws the question field; calls `onask` with the question when it is sent.
-->
<script lang="ts">
	let { asking, onask }: { asking: boolean; onask: (question: string) => void } = $props();

	let question = $state('');

	function send(event: SubmitEvent): void {
		event.preventDefault();
		if (question.trim() !== '') {
			onask(question);
		}
	}
</script>

<form class="question" onsubmit={send}>
	<input
		type="text"
		bind:value={question}
		placeholder="Stel een vraag over het beleid"
		aria-label="Vraag"
		disabled={asking}
	/>
	<button type="submit" disabled={asking}>Vraag</button>
</form>

<style>
	.question {
		display: flex;
		gap: var(--space-2);
	}

	input {
		flex: 1;
		padding: var(--space-2) var(--space-3);
		border: 1px solid var(--colour-border);
		border-radius: var(--radius);
		background: var(--colour-surface);
		color: var(--colour-text);
		font: inherit;
	}

	button {
		padding: var(--space-2) var(--space-4);
		border: none;
		border-radius: var(--radius);
		background: var(--colour-section);
		color: var(--colour-background);
		font: inherit;
		font-weight: 600;
		cursor: pointer;
	}

	button:disabled,
	input:disabled {
		opacity: 0.5;
		cursor: default;
	}
</style>
