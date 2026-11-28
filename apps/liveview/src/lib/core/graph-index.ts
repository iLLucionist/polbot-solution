/** Pure lookups on the graph that the frames and the drawing need. */
import type { Graph } from '#lib/contracts/graph.ts';

/** Return the section of every chunk the graph knows. */
export function sectionOfChunk(graph: Graph): ReadonlyMap<string, string> {
	return new Map(
		graph.nodes.flatMap((node) =>
			node.chunk_ids.map((chunkId): [string, string] => [chunkId, node.id])
		)
	);
}

/**
 * Return the document of every section and chapter, found over `part_of`.
 *
 * A section reaches its document directly or through its chapter (design §13.8); the page
 * draws no link of its own for it. A node that reaches no document is left out.
 */
export function documentOf(graph: Graph): ReadonlyMap<string, string> {
	const kinds = new Map(graph.nodes.map((node) => [node.id, node.kind]));
	const partOf = new Map(
		graph.edges
			.filter((edge) => edge.kind === 'part_of')
			.map((edge): [string, string] => [edge.source, edge.target])
	);

	// Up from a section to its chapter, and from there, or from the section, to the document
	const documents = new Map<string, string>();
	for (const node of graph.nodes) {
		const parent = partOf.get(node.id);
		if (parent === undefined) {
			continue;
		}
		const document = kinds.get(parent) === 'chapter' ? partOf.get(parent) : parent;
		if (document !== undefined && kinds.get(document) === 'document') {
			documents.set(node.id, document);
		}
	}
	return documents;
}
