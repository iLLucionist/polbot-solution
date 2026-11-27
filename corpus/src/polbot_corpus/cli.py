"""Command line of the corpus tool: `validate`, `build` and `index`; exit code 1 on a failure."""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import tiktoken
from azure.core.exceptions import AzureError
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from openai import OpenAI, OpenAIError

from polbot_corpus.build import build_corpus
from polbot_corpus.chunking import CountTokens
from polbot_corpus.discover import CorpusError, load_documents
from polbot_corpus.embed import openai_embedder
from polbot_corpus.indexing import index_corpus, index_definition, read_chunks
from polbot_corpus.settings import CorpusSettings, load_outputs, load_settings

# The defaults hold when the tool runs from the repository root, like docs/NOTES.md says.
CONFIG_FILE = Path("config/application.yaml")

COGNITIVE_SERVICES_SCOPE = "https://cognitiveservices.azure.com/.default"

logger = logging.getLogger("polbot_corpus")


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Return the command and its options from the command line."""
    # The option every command takes, and the one of the commands that read the documents.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", type=Path, default=CONFIG_FILE, help="application.yaml")
    documents = argparse.ArgumentParser(add_help=False)
    documents.add_argument("--source", type=Path, required=True, help="the documents/ folder")

    # The commands.
    parser = argparse.ArgumentParser(prog="polbot-corpus")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "validate", parents=[common, documents], help="check the documents and sidecars"
    )
    build = commands.add_parser(
        "build", parents=[common, documents], help="write corpus.jsonl and manifest"
    )
    build.add_argument("--out", type=Path, required=True, help="the output folder")
    index = commands.add_parser("index", parents=[common], help="embed and rebuild the index")
    index.add_argument("--in", dest="corpus_file", type=Path, required=True, help="corpus.jsonl")
    index.add_argument(
        "--environment", required=True, help="reads .local/outputs.<environment>.json"
    )
    return parser.parse_args(argv)


def token_counter() -> CountTokens:
    """Return a function that counts tokens with cl100k_base, the encoding of the embedding model.

    tiktoken downloads the encoding once and caches it.
    """
    encoding = tiktoken.get_encoding("cl100k_base")
    return lambda text: len(encoding.encode_ordinary(text))


def run_index(corpus_file: Path, environment: str, settings: CorpusSettings) -> int:
    """Index the chunks of `corpus_file` with the az login; return the document count."""
    # What to index, and where: the outputs that the deploy scripts wrote (design §12.2).
    chunks = read_chunks(corpus_file)
    outputs = load_outputs(Path(f".local/outputs.{environment}.json"))
    definition = index_definition(
        outputs.search_index_name, settings.search_analyzer, settings.embedding_dimensions
    )

    # The clients, each with an Entra token: no keys (design §7.2).
    credential = DefaultAzureCredential()
    model = OpenAI(
        base_url=f"{outputs.foundry_endpoint.rstrip('/')}/openai/v1/",
        api_key=get_bearer_token_provider(credential, COGNITIVE_SERVICES_SCOPE),
    )
    embed = openai_embedder(model, outputs.embedding_deployment_name, settings.embedding_dimensions)
    index_client = SearchIndexClient(outputs.search_endpoint, credential)
    search_client = SearchClient(outputs.search_endpoint, outputs.search_index_name, credential)
    return index_corpus(chunks, definition, embed, index_client, search_client)


def configure_logging() -> None:
    """Log the messages of this tool at INFO, one line each, and those of the SDKs from WARNING.

    The Azure SDK and httpx log every request with its headers at INFO; the tool logs
    counts and IDs only.
    """
    logging.basicConfig(format="%(message)s")
    logger.setLevel(logging.INFO)


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return its exit code."""
    arguments = parse_arguments(argv)
    configure_logging()
    try:
        settings = load_settings(arguments.config)
    except FileNotFoundError:
        print(f"polbot-corpus: {arguments.config}: config file not found", file=sys.stderr)
        return 1
    try:
        if arguments.command == "validate":
            documents = load_documents(arguments.source, settings.authorization_mode)
            logger.info("validate: %d documents valid", len(documents))
        elif arguments.command == "build":
            chunks = build_corpus(arguments.source, arguments.out, settings, token_counter())
            logger.info("build: %d chunks written to %s", len(chunks), arguments.out)
        else:
            count = run_index(arguments.corpus_file, arguments.environment, settings)
            logger.info("index: %d documents in the index, as many as chunks", count)
    except CorpusError as error:
        for problem in error.problems:
            print(f"polbot-corpus: {problem}", file=sys.stderr)
        return 1
    except FileNotFoundError as error:
        print(f"polbot-corpus: {error.filename}: file not found", file=sys.stderr)
        return 1
    except (AzureError, OpenAIError) as error:
        print(f"polbot-corpus: {arguments.command}: {error}", file=sys.stderr)
        return 1
    return 0
