<!-- @component Binds a TextArea to a value, shows it, and clears it on Enter as a page does, for its test. -->
<script lang="ts">
	import TextArea from './TextArea.svelte';

	let { onsubmit }: { onsubmit: (text: string) => void } = $props();

	let value = $state('');

	/** Reports the text and clears the value, as the page does after sending. */
	function submit(text: string): void {
		onsubmit(text);
		value = '';
	}
</script>

<TextArea bind:value label="Vraag" maxHeight={120} onsubmit={submit} />
<output>{value}</output>
