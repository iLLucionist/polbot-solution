import { fireEvent, render, screen } from '@testing-library/svelte';
import { expect, test, vi } from 'vitest';

import PillList from './PillList.svelte';

const items = [
	{ id: 'cost', label: 'Wat kost het?' },
	{ id: 'later', label: 'Kan het later?' }
];

test('a pill list shows a button per item', () => {
	render(PillList, { items, icon: 'reply', onselect: () => {} });

	const names = screen.getAllByRole('button').map((button) => button.textContent.trim());

	expect(names).toEqual(['Wat kost het?', 'Kan het later?']);
});

test('a pill reports its id', async () => {
	const onselect = vi.fn();
	render(PillList, { items, icon: 'reply', onselect });

	await fireEvent.click(screen.getByRole('button', { name: 'Kan het later?' }));

	expect(onselect).toHaveBeenCalledWith('later');
});

test('an empty pill list shows no button', () => {
	render(PillList, { items: [], icon: 'reply', onselect: () => {} });

	const buttons = screen.queryAllByRole('button');

	expect(buttons).toEqual([]);
});

test('a pill takes the focus', () => {
	render(PillList, { items, icon: 'reply', onselect: () => {} });
	const pill = screen.getByRole('button', { name: 'Wat kost het?' });

	pill.focus();

	expect(document.activeElement).toBe(pill);
});
