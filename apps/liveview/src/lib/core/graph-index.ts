/** Pure lookups on the graph that the frames and the drawing need. */
import type { EdgeKind, Graph } from '#lib/contracts/graph.ts';

/** The kind of a drawn link: an edge of the graph, or a section or chapter in its document. */
export type ViewLinkKind = EdgeKind | 'in_document';

/** One link the canvas draws. */
export interface ViewLink {
	readonly source: string;
	readonly target: string;
	readonly kind: ViewLinkKind;
}

/** Return the section of every chunk the graph knows. */
export function sectionOfChunk(graph: Graph): ReadonlyMap<string, string> {
	return new Map(
		graph.nodes.flatMap((node) =>
			node.chunk_ids.map((chunkId): [string, string] => [chunkId, node.id])
		)
	);
}

/**
 * Return the links to draw: every edge, plus a link from each section and chapter to its
 * document, which the graph has no edge for (design §13.8), so a document draws as a cluster.
 */
export function viewLinks(graph: Graph): readonly ViewLink[] {
	const toDocument = graph.nodes.flatMap((node): ViewLink[] =>
		node.document_id === null
			? []
			: [{ source: node.id, target: node.document_id, kind: 'in_document' }]
	);
	return [...graph.edges, ...toDocument];
}
