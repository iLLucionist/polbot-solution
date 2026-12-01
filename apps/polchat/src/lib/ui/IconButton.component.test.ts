import { fireEvent, render, screen } from '@testing-library/svelte';
import { expect, test, vi } from 'vitest';

import IconButton from './IconButton.svelte';
import { icons } from './icons.ts';

const props = { icon: 'compose', label: 'Nieuw gesprek', onclick: () => {} } as const;

test('an icon button is named by its label', () => {
	render(IconButton, props);

	const button = screen.queryByRole('button', { name: 'Nieuw gesprek' });

	expect(button).not.toBeNull();
});

test('an icon button shows its label as a tooltip', () => {
	render(IconButton, props);

	const button = screen.getByRole('button', { name: 'Nieuw gesprek' });

	expect(button.getAttribute('title')).toBe('Nieuw gesprek');
});

test('an icon button draws its icon', () => {
	const { container } = render(IconButton, { ...props, size: 'sm' });

	const paths = Array.from(container.querySelectorAll('path'), (path) => path.getAttribute('d'));

	expect(paths).toEqual(icons.compose.map((shape) => shape.d));
});

test('an icon button reports its click', async () => {
	const onclick = vi.fn();
	render(IconButton, { ...props, onclick });

	await fireEvent.click(screen.getByRole('button', { name: 'Nieuw gesprek' }));

	expect(onclick).toHaveBeenCalledOnce();
});

// jsdom hands a dispatched click to a disabled button; a browser does not, so the property is the proof
test('a disabled icon button cannot be pressed', () => {
	render(IconButton, { ...props, disabled: true });

	const button = screen.getByRole('button', { name: 'Nieuw gesprek' });

	expect(button).toHaveProperty('disabled', true);
});

test('an icon button takes the focus', () => {
	render(IconButton, props);
	const button = screen.getByRole('button', { name: 'Nieuw gesprek' });

	button.focus();

	expect(document.activeElement).toBe(button);
});
