import { render } from '@testing-library/svelte';
import { expect, test } from 'vitest';

import Icon from './Icon.svelte';
import { icons } from './icons.ts';

test('an icon draws the paths of its name', () => {
	const { container } = render(Icon, { name: 'graph' });

	const paths = Array.from(container.querySelectorAll('path'), (path) => path.getAttribute('d'));

	expect(paths).toEqual(icons.graph.map((shape) => shape.d));
});

test('a solid shape is filled and has no line', () => {
	const { container } = render(Icon, { name: 'more' });

	const path = container.querySelector('path');

	expect([path?.getAttribute('fill'), path?.getAttribute('stroke')]).toEqual([
		'currentColor',
		'none'
	]);
});

test('an icon is hidden from a screen reader', () => {
	const { container } = render(Icon, { name: 'info', size: 'sm' });

	const svg = container.querySelector('svg');

	expect(svg?.getAttribute('aria-hidden')).toBe('true');
});
