/** The one function that makes the class string of a base component with variants. */

/** Each variant of a component: its name, and per value the classes that value adds. */
export type Variants = Readonly<Record<string, Readonly<Record<string, string>>>>;

/** One chosen value for every variant of a component. */
export type Chosen<V extends Variants> = { readonly [K in keyof V]: keyof V[K] & string };

/**
 * Joins the base classes and the classes of each chosen value.
 *
 * The variants come in the order of `options`.
 */
export function variants<V extends Variants>(base: string, options: V, chosen: Chosen<V>): string {
	const values: Readonly<Record<string, string>> = chosen;
	const picked = Object.entries(options).map(([name, classes]) => classes[values[name]]);
	return [base, ...picked].join(' ');
}
