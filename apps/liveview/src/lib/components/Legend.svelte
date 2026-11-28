<!-- @component
Draws the legend: what a colour, a ring and the moving dots on an edge mean.
-->
<script lang="ts">
	const kinds = [
		{ colour: 'concept', label: 'Begrip' },
		{ colour: 'section', label: 'Sectie (artikel)' },
		{ colour: 'topic', label: 'Onderwerp' },
		{ colour: 'document', label: 'Document' },
		{ colour: 'chapter', label: 'Hoofdstuk' }
	];
</script>

<ul class="legend">
	{#each kinds as kind (kind.colour)}
		<li><span class="dot" style:background="var(--colour-{kind.colour})"></span>{kind.label}</li>
	{/each}
	<li><span class="dot dim"></span>Niet geraakt (tijdens een zoekstap)</li>
	<li><span class="dot skipped"></span>Overgeslagen: hangt aan te veel secties</li>
	<li><span class="ring"></span>Opgehaald: Search koos of trof deze sectie</li>
	<li><span class="travelled"></span>De stap liep over dit verband</li>
</ul>

<style>
	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-2) var(--space-4);
		margin: 0;
		padding: 0;
		list-style: none;
		font-size: 0.875rem;
		color: var(--colour-muted);
	}

	li {
		display: flex;
		align-items: center;
		gap: var(--space-2);
	}

	.dot,
	.ring {
		display: inline-block;
		width: 0.75rem;
		height: 0.75rem;
		border-radius: 50%;
	}

	.dim {
		background: var(--colour-dim);
	}

	.skipped {
		background: var(--colour-skipped);
	}

	.ring {
		box-sizing: border-box;
		border: 2px solid var(--colour-fetched);
	}

	.travelled {
		display: inline-block;
		width: 1.25rem;
		border-top: 2px dotted var(--colour-travelled);
	}
</style>
