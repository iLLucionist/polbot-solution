<!-- @component
Draws the graph in 3D and lights the nodes, rings and edges of the current frame.
The only file that knows `3d-force-graph` and `three`.
-->
<script lang="ts">
	import ForceGraph3D, { type ForceGraph3DInstance, type NodeObject } from '3d-force-graph';
	import { untrack } from 'svelte';
	import type { Attachment } from 'svelte/attachments';
	import { Mesh, MeshBasicMaterial, TorusGeometry } from 'three';

	import type { Graph, NodeKind } from '#lib/contracts/graph.ts';
	import type { Frame } from '#lib/core/frames.ts';
	import { viewLinks, type ViewLinkKind } from '#lib/core/graph-index.ts';

	let { graph, frame }: { graph: Graph; frame: Frame | null } = $props();

	// The library writes positions into these objects, so it gets copies of the graph
	interface CanvasNode {
		id: string;
		kind: NodeKind;
		label: string;
	}
	interface CanvasLink {
		source: string;
		target: string;
		kind: ViewLinkKind;
	}
	type Colours = Record<NodeKind | 'background' | 'dim' | 'link' | 'travelled' | 'fetched', string>;
	type End = string | number | NodeObject | undefined;

	const sizes: Record<NodeKind, number> = {
		document: 6,
		chapter: 2,
		section: 2,
		concept: 3,
		topic: 4
	};

	// Plain variables, not state: the attachment must not re-run on every frame. The library
	// types its callbacks with its own node type, so the kind of a node is looked up by its ID.
	let canvas: ForceGraph3DInstance | null = null;
	let colours: Colours | null = null;
	let kinds: ReadonlyMap<string, NodeKind> = new Map();
	// eslint-disable-next-line svelte/prefer-svelte-reactivity -- the rings are three objects, not state
	const rings = new Map<string, Mesh>();

	// The colours live in app.css; the canvas reads them once, so the legend and the drawing agree
	function readColours(element: HTMLElement): Colours {
		const style = getComputedStyle(element);
		const read = (name: string) => style.getPropertyValue(`--colour-${name}`).trim();
		return {
			document: read('document'),
			chapter: read('chapter'),
			section: read('section'),
			concept: read('concept'),
			topic: read('topic'),
			background: read('background'),
			dim: read('dim'),
			link: read('link'),
			travelled: read('travelled'),
			fetched: read('fetched')
		};
	}

	function endId(end: End): string {
		return typeof end === 'object' ? String(end.id) : String(end);
	}

	function restyle(current: Frame | null): void {
		if (canvas === null || colours === null) {
			return;
		}
		const palette = colours;
		const lit = new Set(current?.lit ?? []);
		const fetched = new Set(current?.fetched ?? []);
		const travelled = new Set(
			(current?.edges ?? []).map((edge) => `${edge.source}>${edge.target}`)
		);
		const isTravelled = (source: End, target: End) =>
			travelled.has(`${endId(source)}>${endId(target)}`);
		const isShown = (node: NodeObject) => current === null || lit.has(String(node.id));
		const kindOf = (node: NodeObject) => kinds.get(String(node.id)) ?? 'section';

		for (const [id, ring] of rings) {
			ring.visible = fetched.has(id);
		}
		canvas
			.nodeColor((node) => (isShown(node) ? palette[kindOf(node)] : palette.dim))
			.nodeVal((node) => sizes[kindOf(node)] * (lit.has(String(node.id)) ? 3 : 1))
			.linkColor((link) =>
				isTravelled(link.source, link.target) ? palette.travelled : palette.link
			)
			.linkDirectionalParticles((link) => (isTravelled(link.source, link.target) ? 4 : 0));
	}

	// The layout is computed before the first picture and never runs again: it restarts only on
	// new graph data, which is set once, and dragging is off. So the graph stands still from the
	// start and between questions. 300 ticks is about what d3 needs to settle at its default decay.
	function createCanvas(
		element: HTMLElement,
		data: { nodes: CanvasNode[]; links: CanvasLink[] },
		newRing: () => Mesh,
		background: string
	): ForceGraph3DInstance {
		return new ForceGraph3D(element)
			.backgroundColor(background)
			.width(element.clientWidth)
			.height(element.clientHeight)
			.enableNodeDrag(false)
			.nodeLabel('label')
			.nodeThreeObjectExtend(true)
			.nodeThreeObject((node) => {
				const ring = newRing();
				rings.set(String(node.id), ring);
				return ring;
			})
			.linkDirectionalParticleWidth(2)
			.linkDirectionalParticleSpeed(0.02)
			.warmupTicks(300)
			.cooldownTicks(0)
			.graphData(data);
	}

	const mount: Attachment<HTMLDivElement> = (element) => {
		// Copies of the graph, and one ring per node from a shared shape, hidden until fetched
		colours = readColours(element);
		const nodes: CanvasNode[] = graph.nodes.map(({ id, kind, label }) => ({ id, kind, label }));
		const links: CanvasLink[] = viewLinks(graph).map((link) => ({ ...link }));
		kinds = new Map(nodes.map((node): [string, NodeKind] => [node.id, node.kind]));
		const ringGeometry = new TorusGeometry(9, 0.7, 8, 32);
		const ringMaterial = new MeshBasicMaterial({ color: colours.fetched });
		const newRing = () => {
			const ring = new Mesh(ringGeometry, ringMaterial);
			ring.visible = false;
			return ring;
		};
		canvas = createCanvas(element, { nodes, links }, newRing, colours.background);
		untrack(() => restyle(frame));

		// The canvas follows the size of its box
		const resize = new ResizeObserver(() =>
			canvas?.width(element.clientWidth).height(element.clientHeight)
		);
		resize.observe(element);

		// Without this the WebGL context leaks
		return () => {
			resize.disconnect();
			canvas?._destructor();
			ringGeometry.dispose();
			ringMaterial.dispose();
			rings.clear();
			canvas = null;
		};
	};

	$effect(() => restyle(frame));
</script>

<div class="canvas" {@attach mount}></div>

<style>
	.canvas {
		width: 100%;
		height: 100%;
	}
</style>
