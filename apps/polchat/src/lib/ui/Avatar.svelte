<!--
@component Initials in a circle. Hidden from a screen reader: the name stands next to it, or in
the label of its button.
-->
<script lang="ts">
	let { initials }: { initials: string } = $props();
</script>

<span
	class="grid size-control-sm flex-none place-items-center rounded-full bg-fill-strong text-caption text-label"
	aria-hidden="true"
>
	{initials}
</span>
