/**
 * The knowledge graph as `/liveview/api/graph` sends it (design §13.8, §4.3).
 *
 * Written by hand after `Node` of `polbot_contracts/graph.py` and `LiveViewEdge` and
 * `LiveViewGraph` of `polbot/api/live_view.py`: nodes and edges only, without what made the
 * graph and without the words of a reference.
 */

/** The kind of a node (design §13.8). */
export type NodeKind = 'document' | 'chapter' | 'section' | 'concept' | 'topic';

/** The kind of an edge (design §13.8). */
export type EdgeKind = 'part_of' | 'refers_to' | 'about' | 'is_a' | 'in_topic' | 'topic_parent';

/** One node of the graph. */
export interface GraphNode {
	readonly id: string;
	readonly kind: NodeKind;
	readonly label: string;
	/** The number in the heading of a section, such as "7.12"; null when it has none. */
	readonly number: string | null;
	/** The other names of a document, or the synonyms of a concept. */
	readonly aliases: readonly string[];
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
