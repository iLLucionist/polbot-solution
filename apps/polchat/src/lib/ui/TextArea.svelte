<!-- @component A text input that grows with its text; Enter reports the text, Shift+Enter starts a new line. -->
<script lang="ts">
	import { autogrow } from './autogrow.ts';

	type Props = {
		value?: string;
		label: string;
		placeholder?: string;
		maxHeight: number;
		disabled?: boolean;
		onsubmit: (text: string) => void;
	};

	let {
		value = $bindable(''),
		label,
		placeholder = '',
		maxHeight,
		disabled = false,
		onsubmit
	}: Props = $props();

	/** Reports the text on Enter; Shift+Enter, and Enter that picks a word in an IME, pass. */
	function onkeydown(event: KeyboardEvent): void {
		if (event.key !== 'Enter' || event.shiftKey || event.isComposing) {
			return;
		}
		event.preventDefault();
		onsubmit(value);
	}
</script>

<textarea
	bind:value
	rows={1}
	aria-label={label}
	{placeholder}
	{disabled}
	{onkeydown}
	{@attach autogrow(maxHeight, () => value)}
	class="block w-full resize-none bg-transparent py-1.5 text-body placeholder:text-label-secondary disabled:cursor-default"
></textarea>
