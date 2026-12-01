<!-- @component The spinning circle, with a label that only a screen reader reads. -->
<script lang="ts">
	let { label }: { label: string } = $props();
</script>

<span role="status" class="inline-flex flex-none">
	<span
		class="size-3.5 animate-spin rounded-full border-2 border-brand/25 border-t-brand"
		aria-hidden="true"
	></span>
	<span class="sr-only">{label}</span>
</span>
