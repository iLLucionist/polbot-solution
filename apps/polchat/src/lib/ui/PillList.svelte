<!-- @component A row of pills, each with the same icon; a pill reports its id. -->
<script lang="ts">
	import Icon from './Icon.svelte';
	import type { IconName } from './icons.ts';

	type Pill = { readonly id: string; readonly label: string };
	type Props = { items: readonly Pill[]; icon: IconName; onselect: (id: string) => void };

	let { items, icon, onselect }: Props = $props();
</script>

<ul class="flex flex-wrap gap-2">
	{#each items as item (item.id)}
		<li>
			<button
				type="button"
				class="group inline-flex min-h-control-row cursor-pointer items-center gap-1.5 rounded-full border border-separator bg-surface py-1.5 pr-3.5 pl-2.5 text-left text-subhead transition-colors hover:border-transparent hover:bg-accent-soft hover:text-accent-text"
				onclick={() => onselect(item.id)}
			>
				<span class="flex text-icon group-hover:text-inherit"><Icon name={icon} size="sm" /></span>
				{item.label}
			</button>
		</li>
	{/each}
</ul>
