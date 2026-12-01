import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test } from 'vitest';

type Rgba = readonly [number, number, number, number];
type Mode = 'light' | 'dark';
type Ground = readonly string[];
type Kind = 'text' | 'graphic';
type Uses = { readonly [K in Kind]?: readonly Ground[] };

// The ratio each kind must reach (style guide, "Uitgangspunten"; WCAG 1.4.3 and 1.4.11)
const minimum: Readonly<Record<Kind, number>> = { text: 4.5, graphic: 3 };

// A token that is only a ground: something else is drawn on it
const ground: Uses = {};

// Every colour token of the style and its uses: as text or as a graphic, each on its grounds.
// A ground is a list of layers, bottom first, from the column "Waarvoor" of the style guide.
// accent-text on fill-strong is the icon of the chosen section, so a graphic there. The brand
// is drawn on bg (the avatar, the spinner); the logo on the sidebar is a logo, which WCAG does
// not hold to a ratio.
const uses: Readonly<Record<string, Uses>> = {
	bg: ground,
	sidebar: ground,
	surface: ground,
	material: ground,
	fill: ground,
	'fill-strong': ground,
	bubble: ground,
	separator: ground,
	'accent-soft': ground,
	'warning-soft': ground,
	'danger-soft': ground,
	scrim: ground,
	label: {
		text: [
			['bg'],
			['sidebar'],
			['surface'],
			['bubble'],
			['sidebar', 'fill-strong'],
			['bg', 'material']
		]
	},
	'label-secondary': { text: [['bg'], ['sidebar'], ['surface'], ['bg', 'fill']] },
	'accent-text': {
		text: [['bg'], ['sidebar'], ['surface'], ['accent-soft']],
		graphic: [['sidebar', 'fill-strong']]
	},
	'on-accent': { text: [['accent']] },
	'warning-text': { text: [['warning-soft']] },
	danger: { text: [['bg'], ['surface'], ['danger-soft'], ['bg', 'material']] },
	'on-danger': { text: [['danger']] },
	icon: { graphic: [['bg'], ['sidebar'], ['surface'], ['bg', 'material']] },
	accent: { graphic: [['bg'], ['sidebar'], ['surface']] },
	brand: { graphic: [['bg']] },
	'graph-1': { graphic: [['bg'], ['sidebar']] },
	'graph-2': { graphic: [['bg'], ['sidebar']] },
	'graph-3': { graphic: [['bg'], ['sidebar']] },
	'graph-4': { graphic: [['bg'], ['sidebar']] },
	'graph-5': { graphic: [['bg'], ['sidebar']] },
	'graph-6': { graphic: [['bg'], ['sidebar']] }
};

function parseColour(text: string): Rgba {
	const hex = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(text);
	if (hex) {
		return [parseInt(hex[1], 16), parseInt(hex[2], 16), parseInt(hex[3], 16), 1];
	}
	const rgb = /^rgb\((\d+) (\d+) (\d+) \/ ([\d.]+)\)$/.exec(text);
	if (!rgb) {
		throw new Error(`not a colour of the style: ${text}`);
	}
	return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3]), Number(rgb[4])];
}

function readTokens(css: string): ReadonlyMap<string, Readonly<Record<Mode, Rgba>>> {
	const declarations = css.matchAll(/--style-color-([\w-]+):\s*light-dark\((.+), (.+)\);/g);
	return new Map(
		Array.from(declarations, ([, name, light, dark]) => [
			name,
			{ light: parseColour(light), dark: parseColour(dark) }
		])
	);
}

function over(top: Rgba, ground: Rgba): Rgba {
	const [r, g, b] = [0, 1, 2].map((i) => top[i] * top[3] + ground[i] * (1 - top[3]));
	return [r, g, b, 1];
}

function luminance(colour: Rgba): number {
	const [r, g, b] = colour
		.slice(0, 3)
		.map((value) => value / 255)
		.map((value) => (value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4));
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: Rgba, b: Rgba): number {
	const [lighter, darker] = [luminance(a), luminance(b)].sort((x, y) => y - x);
	return (lighter + 0.05) / (darker + 0.05);
}

const tokens = readTokens(readFileSync(join(import.meta.dirname, 'polbot.css'), 'utf8'));

function colourOf(name: string, mode: Mode): Rgba {
	const token = tokens.get(name);
	if (!token) {
		throw new Error(`no token color-${name} in the style`);
	}
	return token[mode];
}

function groundOf(layers: Ground, mode: Mode): Rgba {
	const black: Rgba = [0, 0, 0, 1];
	return layers.reduce((below, layer) => over(colourOf(layer, mode), below), black);
}

const modes: readonly Mode[] = ['light', 'dark'];
const kindsOfUse: readonly Kind[] = ['text', 'graphic'];

function casesOf(name: string, tokenUses: Uses) {
	const pairs = kindsOfUse.flatMap((kind) =>
		(tokenUses[kind] ?? []).map((layers) => ({ name, kind, layers }))
	);
	return pairs.flatMap((pair) => modes.map((mode) => ({ ...pair, mode })));
}

const cases = Object.entries(uses).flatMap(([name, tokenUses]) => casesOf(name, tokenUses));

test('every colour token of a style has a kind', () => {
	const inStyle = [...tokens.keys()].sort();

	const withKind = Object.keys(uses).sort();

	expect(inStyle).toEqual(withKind);
});

test.each(cases)(
	'every token of a style reaches the contrast of its kind on its ground, light and dark: $name as $kind on $layers, $mode',
	({ name, kind, layers, mode }) => {
		const below = groundOf(layers, mode);

		const ratio = contrast(over(colourOf(name, mode), below), below);

		expect(ratio).toBeGreaterThanOrEqual(minimum[kind]);
	}
);
