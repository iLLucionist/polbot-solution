<!-- @component Renders a Badge with a text as its content, for its test. -->
<script lang="ts">
	import type { ComponentProps } from 'svelte';

	import Badge from './Badge.svelte';

	type Props = Omit<ComponentProps<typeof Badge>, 'children'> & { text: string };

	let { text, ...rest }: Props = $props();
</script>

<Badge {...rest}>{text}</Badge>
