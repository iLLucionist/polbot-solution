<!-- @component A pill with text: neutral (the AI label) or accent. -->
<script lang="ts">
	import type { Snippet } from 'svelte';

	import { variants } from './variants.ts';

	type Props = { tone: 'neutral' | 'accent'; children: Snippet };

	let { tone, children }: Props = $props();

	const base = 'inline-flex items-center rounded-full px-2 py-0.5 text-footnote';
	const options = {
		tone: {
			neutral: 'bg-fill text-label-secondary',
			accent: 'bg-accent-soft text-accent-text'
		}
	};
</script>

<span class={variants(base, options, { tone })}>{@render children()}</span>
