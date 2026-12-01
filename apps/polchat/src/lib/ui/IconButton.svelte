<!-- @component A button with only an icon; its label names it for a screen reader and as a tooltip. -->
<script lang="ts">
	import Icon from './Icon.svelte';
	import type { IconName } from './icons.ts';

	type Props = {
		icon: IconName;
		label: string;
		size?: 'md' | 'sm';
		disabled?: boolean;
		onclick: () => void;
	};

	let { icon, label, size = 'md', disabled = false, onclick }: Props = $props();
</script>

<button
	type="button"
	aria-label={label}
	title={label}
	{disabled}
	{onclick}
	class="grid size-control-sm flex-none cursor-pointer place-items-center rounded-sm text-icon enabled:hover:bg-fill enabled:hover:text-label disabled:cursor-default"
>
	<Icon name={icon} {size} />
</button>
