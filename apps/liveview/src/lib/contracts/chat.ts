/** The answer of `POST /v1/chat`, after `ChatResponse` in `polbot/models/chat.py` (design §5.2). */

/** The outcome of a turn (design §5.3). */
export type Outcome =
	'answered' | 'insufficient_information' | 'unauthorized' | 'error' | 'blocked';

/** One valid source of an answer, under the fragment number the answer cites it with. */
export interface Citation {
	readonly number: number;
	readonly title: string;
	readonly section: string | null;
	readonly page: number | null;
	readonly content: string;
	readonly url: string;
}

/** The JSON answer of `POST /v1/chat`. */
export interface ChatAnswer {
	readonly answer: string;
	readonly citations: readonly Citation[];
	readonly follow_up_questions: readonly string[];
	readonly outcome: Outcome;
	/** Null only for `answered`; the reasons are not listed here because the page only shows them. */
	readonly outcome_reason: string | null;
	readonly turn_id: string;
}
