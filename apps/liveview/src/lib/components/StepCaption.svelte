<!-- @component
Draws the step on screen in words, for a viewer who cannot follow the motion.
-->
<script lang="ts">
	import type { FrameStep } from '#lib/core/frames.ts';

	let { step }: { step: FrameStep | null } = $props();

	const captions: Record<FrameStep, string> = {
		seeds: 'Startpunten: de begrippen die in de vraag staan',
		broader: 'Bredere begrippen: waar een startpunt een vorm van is',
		pointed: 'Aangewezen: de secties over die begrippen',
		hits: 'Treffers: wat het zoeken vond',
		candidates: 'Meegekomen: wat vanuit de treffers bij hoort, langs een verwijzing',
		end: 'Opgehaald: de secties waaruit de tekst voor het antwoord komt'
	};
</script>

<p class="caption" aria-live="polite">{step === null ? 'Wacht op een vraag' : captions[step]}</p>

<style>
	.caption {
		margin: 0;
		font-size: 1.125rem;
	}
</style>
