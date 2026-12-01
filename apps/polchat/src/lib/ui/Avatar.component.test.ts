import { render, screen } from '@testing-library/svelte';
import { expect, test } from 'vitest';

import Avatar from './Avatar.svelte';

test('an avatar shows its initials', () => {
	render(Avatar, { initials: 'SV' });

	const avatar = screen.queryByText('SV');

	expect(avatar).not.toBeNull();
});

test('an avatar is hidden from a screen reader', () => {
	render(Avatar, { initials: 'SV' });

	const avatar = screen.getByText('SV');

	expect(avatar.getAttribute('aria-hidden')).toBe('true');
});
