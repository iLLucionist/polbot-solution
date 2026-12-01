import { expect, test } from 'vitest';

import { type Chosen, variants } from './variants.ts';

const button = {
	kind: { primary: 'bg-accent text-on-accent', danger: 'bg-danger text-on-danger' },
	size: { md: 'h-control-md', sm: 'h-control-sm' }
};

test('the variants function joins the base and the chosen variant', () => {
	const options = { kind: button.kind };

	const classes = variants('rounded-md', options, { kind: 'danger' });

	expect(classes).toBe('rounded-md bg-danger text-on-danger');
});

test('the variants function joins every variant in the order of the options', () => {
	const chosen: Chosen<typeof button> = { size: 'sm', kind: 'primary' };

	const classes = variants('rounded-md', button, chosen);

	expect(classes).toBe('rounded-md bg-accent text-on-accent h-control-sm');
});
