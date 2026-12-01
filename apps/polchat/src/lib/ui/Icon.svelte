<!-- @component One icon of the set, 18 or 16 px, drawn in the colour of its parent. -->
<script lang="ts">
	import { iconGrid, iconLine, type IconName, icons } from './icons.ts';
	import { variants } from './variants.ts';

	type Props = { name: IconName; size?: 'md' | 'sm' };

	let { name, size = 'md' }: Props = $props();

	const options = { size: { md: 'size-icon', sm: 'size-icon-sm' } };
</script>

<svg
	viewBox="0 0 {iconGrid} {iconGrid}"
	class={variants('flex-none', options, { size })}
	fill="none"
	stroke="currentColor"
	stroke-width={iconLine}
	stroke-linecap="round"
	stroke-linejoin="round"
	aria-hidden="true"
>
	{#each icons[name] as shape, index (index)}
		<path
			d={shape.d}
			fill={shape.solid ? 'currentColor' : 'none'}
			stroke={shape.solid ? 'none' : 'currentColor'}
		/>
	{/each}
</svg>
