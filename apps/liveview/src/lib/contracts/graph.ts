/**
 * The knowledge graph as `/liveview/api/graph` sends it (design §13.8, §4.3).
 *
 * Provisional: written by hand before the contracts of C18 unit A
 * (`polbot_contracts/graph.py`) exist. Unit B aligns the route with these types,
 * or these types with the route.
 */

/** The kind of a node (design §13.8). */
export type NodeKind = 'document' | 'chapter' | 'section' | 'concept' | 'topic';

/** The kind of an edge (design §13.8). */
export type EdgeKind = 'part_of' | 'refers_to' | 'about' | 'is_a' | 'in_topic' | 'topic_parent';

/** One node of the graph. */
export interface GraphNode {
	readonly id: string;
	readonly kind: NodeKind;
	/** Title of a document, heading of a section, number of a chapter, label of a concept or topic. */
	readonly label: string;
	/** The document a section or chapter belongs to; null for a document, concept or topic. */
	readonly document_id: string | null;
	/** The chunks of a section; empty for every other kind. */
	readonly chunk_ids: readonly string[];
}

/** One edge of the graph, from `source` to `target`. */
export interface GraphEdge {
	readonly source: string;
	readonly target: string;
	readonly kind: EdgeKind;
}

/** The whole graph. */
export interface Graph {
	readonly nodes: readonly GraphNode[];
	readonly edges: readonly GraphEdge[];
}
