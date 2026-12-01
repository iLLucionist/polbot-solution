/**
 * The icon set of the page: line drawings on a grid of 24, in the style of the mock-up
 * (style guide, "Pictogrammen"). The circles and rectangles of the mock-up are written as paths,
 * so an icon is a list of paths only.
 */

/** The size of the grid every path is drawn on. */
export const iconGrid = 24;

/** The width of a line, on the grid. */
export const iconLine = 1.7;

/** The name of every icon, in the order of the mock-up. */
export const iconNames = [
	'compose',
	'sidebar',
	'more',
	'arrow-up',
	'chevron-down',
	'updown',
	'external',
	'search',
	'info',
	'warning',
	'error',
	'doc',
	'reply',
	'sun',
	'moon',
	'display',
	'signout',
	'pencil',
	'chat',
	'pulse',
	'graph',
	'copy',
	'check',
	'chevron-left',
	'plus',
	'minus',
	'fit',
	'compass',
	'inspector',
	'close',
	'trash'
] as const;

/** The name of one icon of the set. */
export type IconName = (typeof iconNames)[number];

/** One path of an icon: a line, or with `solid` a filled shape without a line. */
export type IconPath = { readonly d: string; readonly solid?: true };

// Shapes drawn more than once
const circle9 = 'M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0';
const frame = 'M6 4.5h12a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3v-9a3 3 0 0 1 3-3z';
const needle = 'M12 5.5l2.5 6.5h-5z';

/** The paths of every icon. */
export const icons: Readonly<Record<IconName, readonly IconPath[]>> = {
	compose: [
		{ d: 'M12 4H7a3 3 0 0 0-3 3v10a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-5' },
		{ d: 'M18.4 3.6a2 2 0 0 1 2.9 2.9L13 14.8l-3.6.8.8-3.6z' }
	],
	sidebar: [{ d: frame }, { d: 'M9 4.5v15' }],
	more: [
		{
			d: 'M4.5 12a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0M10.5 12a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0M16.5 12a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0',
			solid: true
		}
	],
	'arrow-up': [{ d: 'M12 19V5M6 11l6-6 6 6' }],
	'chevron-down': [{ d: 'M6 9l6 6 6-6' }],
	updown: [{ d: 'M8 9l4-4 4 4M8 15l4 4 4-4' }],
	external: [{ d: 'M14 4h6v6M20 4l-9 9M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4' }],
	search: [{ d: 'M4.5 11a6.5 6.5 0 1 0 13 0a6.5 6.5 0 1 0-13 0' }, { d: 'M20 20l-4.4-4.4' }],
	info: [
		{ d: circle9 },
		{ d: 'M12 11v5' },
		{ d: 'M11 7.8a1 1 0 1 0 2 0a1 1 0 1 0-2 0', solid: true }
	],
	warning: [
		{ d: 'M10.3 4.2 2.9 17a2 2 0 0 0 1.7 3h14.8a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z' },
		{ d: 'M12 9.5v4' },
		{ d: 'M11 16.8a1 1 0 1 0 2 0a1 1 0 1 0-2 0', solid: true }
	],
	error: [{ d: circle9 }, { d: 'M15 9l-6 6M9 9l6 6' }],
	doc: [
		{ d: 'M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z' },
		{ d: 'M14 3v5h5M9 13h6M9 17h4' }
	],
	reply: [{ d: 'M5 5v6a4 4 0 0 0 4 4h10M15 11l4 4-4 4' }],
	sun: [
		{ d: 'M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0' },
		{
			d: 'M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4'
		}
	],
	moon: [{ d: 'M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z' }],
	display: [
		{ d: 'M5 4h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z' },
		{ d: 'M8 20h8M12 16v4' }
	],
	signout: [{ d: 'M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 8l-4 4 4 4M6 12h10' }],
	pencil: [{ d: 'M16.9 4.5a2 2 0 0 1 2.8 2.8L8 19l-4 1 1-4z' }],
	chat: [{ d: 'M20 11.5a7.5 7.5 0 0 1-10.9 6.7L4.5 19.5l1.2-4.1A7.5 7.5 0 1 1 20 11.5z' }],
	pulse: [{ d: 'M3 12h4l2.5-6 5 12 2.5-6h4' }],
	graph: [
		{
			d: 'M3.5 6a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0M15.5 8a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0M7.5 18a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0'
		},
		{ d: 'M8.5 6.3l7 1.4M6.8 8.4l2.4 7.2M16.5 10l-5 6' }
	],
	copy: [
		{
			d: 'M10.5 8h7a2.5 2.5 0 0 1 2.5 2.5v7a2.5 2.5 0 0 1-2.5 2.5h-7A2.5 2.5 0 0 1 8 17.5v-7A2.5 2.5 0 0 1 10.5 8z'
		},
		{ d: 'M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2' }
	],
	check: [{ d: 'M5 12.5l4.5 4.5L19 7.5' }],
	'chevron-left': [{ d: 'M15 6l-6 6 6 6' }],
	plus: [{ d: 'M12 5v14M5 12h14' }],
	minus: [{ d: 'M5 12h14' }],
	fit: [
		{
			d: 'M4 9V6a2 2 0 0 1 2-2h3M15 4h3a2 2 0 0 1 2 2v3M20 15v3a2 2 0 0 1-2 2h-3M9 20H6a2 2 0 0 1-2-2v-3'
		}
	],
	// The north half of the needle is filled and keeps its line, as in the mock-up
	compass: [{ d: circle9 }, { d: needle, solid: true }, { d: needle }, { d: 'M9.5 12h5L12 18.5z' }],
	inspector: [{ d: frame }, { d: 'M15 4.5v15' }],
	close: [{ d: 'M6 6l12 12M18 6L6 18' }],
	trash: [
		{
			d: 'M4 7h16M9 7V4.5h6V7M6.5 7l1 12.5a1.5 1.5 0 0 0 1.5 1.4h6a1.5 1.5 0 0 0 1.5-1.4l1-12.5'
		}
	]
};
