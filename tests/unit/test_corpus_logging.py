import subprocess
import sys

# A fresh interpreter, as the command line runs: under pytest the root logger already
# has handlers, so logging.basicConfig does nothing there.
SCRIPT = """
import logging
from polbot_corpus.cli import configure_logging
configure_logging()
logging.getLogger("polbot_corpus.indexing").info("upload: 301 documents")
logging.getLogger("azure.core.pipeline.policies.http_logging_policy").info("Request URL: ...")
logging.getLogger("httpx").info("HTTP Request: POST ...")
"""


def run_logging_script() -> list[str]:
    result = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True)
    return result.stderr.splitlines()


def test_the_tool_logs_its_own_counts() -> None:
    lines = run_logging_script()

    assert "upload: 301 documents" in lines


def test_sdk_requests_and_headers_are_not_logged() -> None:
    lines = run_logging_script()

    assert lines == ["upload: 301 documents"]
