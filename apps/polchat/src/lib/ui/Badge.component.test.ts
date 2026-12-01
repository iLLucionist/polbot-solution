import { render, screen } from '@testing-library/svelte';
import { expect, test } from 'vitest';

import BadgeTest from './Badge.test.svelte';

test.each(['neutral', 'accent'] as const)('a badge of each tone shows its content: %s', (tone) => {
	render(BadgeTest, { tone, text: 'Gegenereerd door AI' });

	const badge = screen.queryByText('Gegenereerd door AI');

	expect(badge).not.toBeNull();
});
