<!-- @component The frame of every page: the style, the icon of the tab and the page itself. -->
<script lang="ts">
	import type { Snippet } from 'svelte';

	import '../app.css';
	import logo from '../assets/polbot.svg';

	let { children }: { children: Snippet } = $props();
</script>

<svelte:head>
	<link rel="icon" href={logo} />
</svelte:head>

{@render children()}
