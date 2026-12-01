<!-- @component The gallery: every base component of lib/ui in every variant (CHAT-01). -->
<script lang="ts">
	import Avatar from '#lib/ui/Avatar.svelte';
	import Badge from '#lib/ui/Badge.svelte';
	import Button from '#lib/ui/Button.svelte';
	import Icon from '#lib/ui/Icon.svelte';
	import IconButton from '#lib/ui/IconButton.svelte';
	import { iconNames } from '#lib/ui/icons.ts';
	import PillList from '#lib/ui/PillList.svelte';
	import Spinner from '#lib/ui/Spinner.svelte';
	import TextArea from '#lib/ui/TextArea.svelte';

	// The variants of each component, so every one is shown
	const sizes = ['md', 'sm'] as const;
	const buttonVariants = ['primary', 'secondary', 'danger'] as const;
	const badgeTones = ['neutral', 'accent'] as const;
	const states = [false, true] as const;
	const pills = [
		{ id: 'cost', label: 'Hoeveel kost het om mijn pensioenopbouw voort te zetten?' },
		{ id: 'later', label: 'Kan ik mijn sabbatical later inkorten?' }
	];

	// What the controls reported last
	let question = $state('');
	let reported = $state('nog niets');

	/** Shows what Enter reported and clears the question, so the text area shrinks again. */
	function send(text: string): void {
		reported = `TextArea: ${text}`;
		question = '';
	}
</script>

<svelte:head>
	<title>Galerij · PolChat</title>
</svelte:head>

<main class="mx-auto flex max-w-reading flex-col gap-8 px-gutter py-8 max-md:px-gutter-phone">
	<h1 class="text-large-title">Galerij</h1>
	<p class="text-footnote text-label-secondary">Laatst gemeld: {reported}</p>

	<section class="flex flex-col gap-3">
		<h2 class="text-headline">Icon</h2>
		{#each sizes as size (size)}
			<div class="flex flex-wrap gap-3 text-icon">
				{#each iconNames as name (name)}
					<span title={name}><Icon {name} {size} /></span>
				{/each}
			</div>
		{/each}
	</section>

	<section class="flex flex-col gap-3">
		<h2 class="text-headline">Button</h2>
		{#each states as disabled (disabled)}
			<div class="flex flex-wrap gap-3">
				{#each buttonVariants as variant (variant)}
					<Button {variant} {disabled} onclick={() => (reported = `Button ${variant}`)}>
						{variant}{disabled ? ' (uit)' : ''}
					</Button>
				{/each}
			</div>
		{/each}
		<div>
			<Button variant="primary" onclick={() => (reported = 'Nieuw gesprek')}>
				<Icon name="compose" size="sm" />Nieuw gesprek
			</Button>
		</div>
	</section>

	<section class="flex flex-col gap-3">
		<h2 class="text-headline">IconButton</h2>
		{#each states as disabled (disabled)}
			<div class="flex gap-2">
				{#each sizes as size (size)}
					<IconButton
						icon={size === 'md' ? 'compose' : 'more'}
						label={size === 'md' ? 'Nieuw gesprek' : 'Meer'}
						{size}
						{disabled}
						onclick={() => (reported = `IconButton ${size}`)}
					/>
				{/each}
			</div>
		{/each}
	</section>

	<section class="flex flex-col gap-3">
		<h2 class="text-headline">TextArea met autogrow</h2>
		<div class="rounded-xl bg-surface px-4 py-1.5 shadow-raised">
			<TextArea
				bind:value={question}
				label="Je vraag"
				placeholder="Stel een vraag over het beleid"
				maxHeight={160}
				onsubmit={send}
			/>
		</div>
		<div class="rounded-xl bg-surface px-4 py-1.5 shadow-raised">
			<TextArea
				label="Uit"
				placeholder="Uitgeschakeld"
				maxHeight={160}
				disabled
				onsubmit={() => {}}
			/>
		</div>
	</section>

	<section class="flex flex-col gap-3">
		<h2 class="text-headline">Spinner, Badge, Avatar</h2>
		<p class="flex items-center gap-2 text-callout text-label-secondary">
			<Spinner label="Bezig" />Ik zoek in de beleidsdocumenten…
		</p>
		<div class="flex items-center gap-3">
			{#each badgeTones as tone (tone)}
				<Badge {tone}>Gegenereerd door AI</Badge>
			{/each}
			<Avatar initials="SV" />
		</div>
	</section>

	<section class="flex flex-col gap-3">
		<h2 class="text-headline">PillList</h2>
		<PillList items={pills} icon="reply" onselect={(id) => (reported = `PillList ${id}`)} />
		<PillList items={[]} icon="reply" onselect={() => {}} />
	</section>
</main>
