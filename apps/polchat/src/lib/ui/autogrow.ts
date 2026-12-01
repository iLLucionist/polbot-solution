/** The behaviour autogrow: a text area that grows with its text up to a maximum height. */
import type { Attachment } from 'svelte/attachments';

/**
 * Makes a text area as high as its text, up to `maxHeight` pixels; above that it scrolls.
 *
 * The attachment reads `text()`, so Svelte runs it again on every change of the text, also a
 * change the page makes (clearing it after sending), which fires no input event. Its cleanup
 * removes the height and overflow it set.
 *
 * @param maxHeight - The highest the text area grows, in pixels.
 * @param text - Gives the current text of the text area.
 */
export function autogrow(maxHeight: number, text: () => string): Attachment<HTMLTextAreaElement> {
	return (element) => {
		// Read for its change only: the height is measured on the element
		text();

		// Measure from the natural height of the text, then cap it
		element.style.height = 'auto';
		const height = Math.min(element.scrollHeight, maxHeight);
		element.style.height = `${height}px`;
		element.style.overflowY = element.scrollHeight > maxHeight ? 'auto' : 'hidden';

		return () => {
			element.style.height = '';
			element.style.overflowY = '';
		};
	};
}
