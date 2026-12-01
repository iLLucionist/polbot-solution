import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test } from 'vitest';

// The image build leaves the repository's assets out (.dockerignore), so the page holds a copy
const pageLogo = join(import.meta.dirname, 'assets', 'polbot.svg');
const repositoryLogo = join(import.meta.dirname, '..', '..', '..', 'assets', 'logo', 'polbot.svg');

test('the logo of the page is the logo of the repository', () => {
	const page = readFileSync(pageLogo, 'utf8');

	const repository = readFileSync(repositoryLogo, 'utf8');

	expect(page).toBe(repository);
});
