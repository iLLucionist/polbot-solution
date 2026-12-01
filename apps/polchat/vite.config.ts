// PolChat: SvelteKit 3 with Tailwind CSS 4, built to static files under /polchat (CHAT-01).
import { execSync } from 'node:child_process';

import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';

export default defineConfig({
	plugins: [
		// Tailwind's SvelteKit guide puts its plugin before sveltekit()
		tailwindcss(),
		sveltekit({
			// SPA mode: ssr is off in +layout.ts, so one fallback page serves every path.
			adapter: adapter({ fallback: 'index.html' }),
			paths: { base: '/polchat' },
			// The commit, not the default timestamp: the same commit builds the same files
			version: { name: execSync('git rev-parse HEAD').toString().trim() }
		})
	],
	test: {
		expect: { requireAssertions: true },
		projects: [
			{
				extends: true,
				test: {
					name: 'unit',
					environment: 'node',
					include: ['src/**/*.test.ts'],
					exclude: ['src/**/*.component.test.ts']
				}
			},
			{
				extends: true,
				// Svelte's testing guide: resolve the browser entry points, though Vitest runs in Node
				resolve: { conditions: ['browser'] },
				test: {
					name: 'component',
					environment: 'jsdom',
					include: ['src/**/*.component.test.ts'],
					// Removes what a test rendered after each test
					setupFiles: ['@testing-library/svelte/vitest']
				}
			},
			{
				extends: true,
				test: { name: 'build', environment: 'node', include: ['tests/**/*.test.ts'] }
			}
		]
	}
});
