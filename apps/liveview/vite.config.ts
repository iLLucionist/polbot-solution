// The live view: SvelteKit 3 built to static files under /liveview (design §4.3).
import { execSync } from 'node:child_process';

import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';

export default defineConfig({
	plugins: [
		sveltekit({
			// SPA mode: ssr is off in +layout.ts, so one fallback page serves every path.
			adapter: adapter({ fallback: 'index.html' }),
			paths: { base: '/liveview' },
			// The commit, not the default timestamp: the same commit builds the same files
			version: { name: execSync('git rev-parse HEAD').toString().trim() }
		})
	],
	test: {
		expect: { requireAssertions: true },
		projects: [
			{
				extends: true,
				test: { name: 'unit', environment: 'node', include: ['src/**/*.test.ts'] }
			},
			{
				extends: true,
				test: { name: 'build', environment: 'node', include: ['tests/**/*.test.ts'] }
			}
		]
	}
});
