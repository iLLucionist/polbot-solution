import { render, screen } from '@testing-library/svelte';
import { expect, test } from 'vitest';

import Spinner from './Spinner.svelte';

test('a spinner tells a screen reader its label', () => {
	render(Spinner, { label: 'Bezig met zoeken' });

	const status = screen.getByRole('status');

	expect(status.textContent.trim()).toBe('Bezig met zoeken');
});
