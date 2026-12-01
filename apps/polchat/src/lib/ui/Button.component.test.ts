import { fireEvent, render, screen } from '@testing-library/svelte';
import { expect, test, vi } from 'vitest';

import ButtonTest from './Button.test.svelte';

test.each(['primary', 'secondary', 'danger'] as const)(
	'a button of each variant shows its content: %s',
	(variant) => {
		render(ButtonTest, { variant, text: 'Bewaar' });

		const button = screen.getByRole('button', { name: 'Bewaar' });

		expect(button.textContent.trim()).toBe('Bewaar');
	}
);

test('a button reports its click', async () => {
	const onclick = vi.fn();
	render(ButtonTest, { variant: 'primary', text: 'Bewaar', onclick });

	await fireEvent.click(screen.getByRole('button', { name: 'Bewaar' }));

	expect(onclick).toHaveBeenCalledOnce();
});

// jsdom hands a dispatched click to a disabled button; a browser does not, so the property is the proof
test('a disabled button cannot be pressed', () => {
	render(ButtonTest, { variant: 'primary', text: 'Bewaar', disabled: true });

	const button = screen.getByRole('button', { name: 'Bewaar' });

	expect(button).toHaveProperty('disabled', true);
});

test('a button is a plain button by default', () => {
	render(ButtonTest, { variant: 'secondary', text: 'Annuleren' });

	const button = screen.getByRole('button', { name: 'Annuleren' });

	expect(button.getAttribute('type')).toBe('button');
});

test('a button told to submit is a submit button', () => {
	render(ButtonTest, { variant: 'primary', text: 'Verstuur', type: 'submit' });

	const button = screen.getByRole('button', { name: 'Verstuur' });

	expect(button.getAttribute('type')).toBe('submit');
});

test('a button takes the focus', () => {
	render(ButtonTest, { variant: 'danger', text: 'Verwijderen' });
	const button = screen.getByRole('button', { name: 'Verwijderen' });

	button.focus();

	expect(document.activeElement).toBe(button);
});

// Runs after the tests above, which each rendered a button: the cleanup of the setup file
// (@testing-library/svelte/vitest) must have removed them all
test('nothing of an earlier test stays on the page', () => {
	const page = document.body.innerHTML;

	expect(page).toBe('');
});
