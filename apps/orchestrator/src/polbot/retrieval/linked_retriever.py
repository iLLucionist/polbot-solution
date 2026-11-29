"""The step from hits as a retriever: the graph points, Search ranks (design §5.8, `hitLinks`).

It wraps another retriever and has the same port, so `ChatService` sees no difference.
"""

from collections.abc import Callable, Collection

from polbot.retrieval.fusion import fuse_by_rank
from polbot.retrieval.hit_links import hit_links
from polbot.retrieval.hybrid_query import hybrid_query, ids_filter
from polbot.retrieval.retriever import Hit, RetrievalError, Retriever
from polbot.retrieval.search_retriever import EmbedQuestion, SearchQueryClient
from polbot.retrieval.security_filter import security_filter
from polbot_contracts.graph import Graph
from polbot_contracts.search_trace import LinkKind, LinkTrace

# What receives the trace of every search: the logs, or the live view (design §5.8, "De trace").
ReportTrace = Callable[[LinkTrace], None]


def check_corpus_commit(hits: tuple[Hit, ...], corpus_commit: str) -> None:
    """Pass when every hit comes from the corpus commit of the graph.

    Raises:
        RetrievalError: When a hit has another corpus commit: graph and index do not
            belong together (design §5.8).
    """
    other = [hit for hit in hits if hit.chunk.corpus_commit != corpus_commit]
    if other:
        raise RetrievalError(f"{len(other)} hits come from another corpus commit than the graph")


class LinkedRetriever:
    """Adds to the hits of an inner retriever the chunks the first hits point at in the graph."""

    def __init__(
        self,
        inner: Retriever,
        graph: Graph,
        client: SearchQueryClient,
        embed: EmbedQuestion,
        kinds: Collection[LinkKind],
        top_k: int,
        max_chunks: int,
        report: ReportTrace,
    ) -> None:
        """Keep the inner retriever, the graph, Search and the values of the step.

        Args:
            inner: the retriever whose hits the step starts from.
            graph: the graph of the corpus build the index holds.
            client: the Search client for the query on the candidates.
            embed: the embedder of the question, the one the inner retriever uses.
            kinds: the links to follow, `hitLinks`.
            top_k: how many of the first hits the step looks at, `topK`.
            max_chunks: how many candidates Search may return, `hitLinksMaxChunks`.
            report: what receives the trace of each search.
        """
        self.inner = inner
        self.graph = graph
        self.client = client
        self.embed = embed
        self.kinds = kinds
        self.top_k = top_k
        self.max_chunks = max_chunks
        self.report = report

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        """Return the hits fused with the best candidates they point at; empty means zero hits.

        Without candidates the hits come back as the inner retriever gave them.

        Raises:
            ValueError: When there are no entitlements, before anything is asked.
            RetrievalError: When a search fails, or a hit comes from another corpus commit.
        """
        # Refuse without entitlements before anything is asked (design §7.3). The value is
        # not kept: the link query builds its own filter from the same rule, in `ids_filter`.
        security_filter(entitlements)

        # Search, and let the graph of the same corpus build point at candidates.
        hits = await self.inner.search(question, entitlements)
        check_corpus_commit(hits, self.graph.corpus_commit)
        hit_ids = [hit.chunk.id for hit in hits]
        candidates, trace = hit_links(hit_ids, self.top_k, self.kinds, self.graph)
        if not candidates:
            self.report(trace)
            return hits

        # Let Search rank the candidates on the question, every one also by vector.
        query_filter = ids_filter(entitlements, candidates)
        link_hits = await hybrid_query(
            self.client, self.embed, question, query_filter, self.max_chunks, len(candidates)
        )
        check_corpus_commit(link_hits, self.graph.corpus_commit)

        # Report what Search chose, and fuse the two lists by place.
        self.report(trace.model_copy(update={"chosen": tuple(hit.chunk.id for hit in link_hits)}))
        return fuse_by_rank([hits, link_hits])
