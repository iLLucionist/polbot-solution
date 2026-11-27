"""Command line of the corpus tool: `validate` and `build`, with exit code 1 on a failure."""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import tiktoken

from polbot_corpus.build import build_corpus
from polbot_corpus.chunking import CountTokens
from polbot_corpus.discover import CorpusError, load_documents
from polbot_corpus.settings import load_settings

# The default holds when the tool runs from the repository root, like docs/NOTES.md says.
CONFIG_FILE = Path("config/application.yaml")

logger = logging.getLogger("polbot_corpus")


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Return the command and its options from the command line."""
    # The options every command takes.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--source", type=Path, required=True, help="the documents/ folder")
    common.add_argument("--config", type=Path, default=CONFIG_FILE, help="application.yaml")

    # The commands.
    parser = argparse.ArgumentParser(prog="polbot-corpus")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", parents=[common], help="check the documents and sidecars")
    build = commands.add_parser("build", parents=[common], help="write corpus.jsonl and manifest")
    build.add_argument("--out", type=Path, required=True, help="the output folder")
    return parser.parse_args(argv)


def token_counter() -> CountTokens:
    """Return a function that counts tokens with cl100k_base, the encoding of the embedding model.

    tiktoken downloads the encoding once and caches it.
    """
    encoding = tiktoken.get_encoding("cl100k_base")
    return lambda text: len(encoding.encode_ordinary(text))


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return its exit code."""
    arguments = parse_arguments(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        settings = load_settings(arguments.config)
    except FileNotFoundError:
        print(f"polbot-corpus: {arguments.config}: config file not found", file=sys.stderr)
        return 1
    try:
        if arguments.command == "validate":
            documents = load_documents(arguments.source, settings.authorization_mode)
            logger.info("validate: %d documents valid", len(documents))
        else:
            chunks = build_corpus(arguments.source, arguments.out, settings, token_counter())
            logger.info("build: %d chunks written to %s", len(chunks), arguments.out)
    except CorpusError as error:
        for problem in error.problems:
            print(f"polbot-corpus: {problem}", file=sys.stderr)
        return 1
    return 0
