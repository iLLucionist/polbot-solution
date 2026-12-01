import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import TextArea from './TextArea.svelte';
import TextAreaTest from './TextArea.test.svelte';

const lineHeight = 24;
const props = { label: 'Vraag', maxHeight: 120, onsubmit: () => {} };

// jsdom lays nothing out, so scrollHeight is 0: give each line of text a height
beforeEach(() => {
	Object.defineProperty(HTMLTextAreaElement.prototype, 'scrollHeight', {
		configurable: true,
		get(this: HTMLTextAreaElement) {
			return this.value.split('\n').length * lineHeight;
		}
	});
});

afterEach(() => {
	Reflect.deleteProperty(HTMLTextAreaElement.prototype, 'scrollHeight');
});

function lines(count: number): string {
	return Array.from({ length: count }, (_, index) => `regel ${index + 1}`).join('\n');
}

test('a text area is named by its label', () => {
	render(TextArea, props);

	const textbox = screen.queryByRole('textbox', { name: 'Vraag' });

	expect(textbox).not.toBeNull();
});

test('a text area shows its placeholder and its value', () => {
	render(TextArea, { ...props, placeholder: 'Stel een vraag', value: 'Hallo' });

	const textbox = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Vraag' });

	expect([textbox.placeholder, textbox.value]).toEqual(['Stel een vraag', 'Hallo']);
});

test('a text area hands what is typed to its binding', async () => {
	render(TextAreaTest, { onsubmit: () => {} });

	await fireEvent.input(screen.getByRole('textbox', { name: 'Vraag' }), {
		target: { value: 'Mag de hond mee?' }
	});

	expect(screen.getByRole('status').textContent).toBe('Mag de hond mee?');
});

test('Enter reports the text and adds no line', async () => {
	const onsubmit = vi.fn();
	render(TextArea, { ...props, value: 'Hallo', onsubmit });

	const passed = await fireEvent.keyDown(screen.getByRole('textbox'), { key: 'Enter' });

	expect(onsubmit).toHaveBeenCalledWith('Hallo');
	expect(passed).toBe(false);
});

test('Shift+Enter adds a line and reports nothing', async () => {
	const onsubmit = vi.fn();
	render(TextArea, { ...props, value: 'Hallo', onsubmit });

	const passed = await fireEvent.keyDown(screen.getByRole('textbox'), {
		key: 'Enter',
		shiftKey: true
	});

	expect(onsubmit).not.toHaveBeenCalled();
	expect(passed).toBe(true);
});

test('Enter while composing reports nothing', async () => {
	const onsubmit = vi.fn();
	render(TextArea, { ...props, value: 'Hallo', onsubmit });

	await fireEvent.keyDown(screen.getByRole('textbox'), { key: 'Enter', isComposing: true });

	expect(onsubmit).not.toHaveBeenCalled();
});

test('a disabled text area cannot be changed', () => {
	render(TextArea, { ...props, disabled: true });

	const textbox = screen.getByRole('textbox', { name: 'Vraag' });

	expect(textbox).toHaveProperty('disabled', true);
});

test('the text area grows with its text', () => {
	render(TextArea, { ...props, value: lines(3) });

	const textbox = screen.getByRole('textbox');

	expect([textbox.style.height, textbox.style.overflowY]).toEqual(['72px', 'hidden']);
});

test('the text area stops at its maximum and scrolls', () => {
	render(TextArea, { ...props, value: lines(6) });

	const textbox = screen.getByRole('textbox');

	expect([textbox.style.height, textbox.style.overflowY]).toEqual(['120px', 'auto']);
});

test('the text area grows with what is typed', async () => {
	render(TextAreaTest, { onsubmit: () => {} });
	const textbox = screen.getByRole('textbox');

	await fireEvent.input(textbox, { target: { value: lines(4) } });

	expect(textbox.style.height).toBe('96px');
});

test('the text area shrinks when the page clears its text', async () => {
	render(TextAreaTest, { onsubmit: () => {} });
	const textbox = screen.getByRole('textbox');
	await fireEvent.input(textbox, { target: { value: lines(4) } });

	await fireEvent.keyDown(textbox, { key: 'Enter' });

	expect(textbox.style.height).toBe('24px');
});
