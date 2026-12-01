<!-- @component Renders a Button with a text as its content, for its test. -->
<script lang="ts">
	import type { ComponentProps } from 'svelte';

	import Button from './Button.svelte';

	type Props = Omit<ComponentProps<typeof Button>, 'children'> & { text: string };

	let { text, ...rest }: Props = $props();
</script>

<Button {...rest}>{text}</Button>
