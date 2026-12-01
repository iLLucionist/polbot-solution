<!-- @component A button with text: primary, secondary or danger. -->
<script lang="ts">
	import type { Snippet } from 'svelte';

	import { variants } from './variants.ts';

	type Props = {
		variant: 'primary' | 'secondary' | 'danger';
		type?: 'button' | 'submit';
		disabled?: boolean;
		onclick?: () => void;
		children: Snippet;
	};

	let { variant, type = 'button', disabled = false, onclick, children }: Props = $props();

	// 36 px high, 44 px on a phone (style guide, "Ruimte en maat")
	const base =
		'inline-flex h-control-md cursor-pointer items-center justify-center gap-1.5 rounded-md px-4 text-callout font-medium whitespace-nowrap disabled:cursor-default disabled:bg-fill-strong disabled:text-label-secondary max-md:h-control-md-phone';
	const options = {
		variant: {
			primary: 'bg-accent text-on-accent',
			secondary: 'bg-fill-strong text-label',
			danger: 'bg-danger text-on-danger'
		}
	};
</script>

<button {type} {disabled} {onclick} class={variants(base, options, { variant })}>
	{@render children()}
</button>
