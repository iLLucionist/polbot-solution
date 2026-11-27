import json
from pathlib import Path

import yaml

from polbot_corpus.cli import parse_arguments
from polbot_corpus.settings import load_outputs, load_settings


def test_outputs_are_read_from_every_section(tmp_path: Path) -> None:
    outputs_file = tmp_path / "outputs.sandbox.json"
    sections = {
        "environment": {"tenantId": "made-up", "searchIndexName": "polbot-corpus"},
        "foundation": {
            "searchEndpoint": "https://srch-made-up.search.windows.net",
            "foundryEndpoint": "https://aif-made-up.openai.azure.com/",
            "embeddingDeploymentName": "embed-made-up",
        },
        "app": {"fqdn": "ca-made-up.example"},
    }
    outputs_file.write_text(json.dumps(sections), encoding="utf-8")

    outputs = load_outputs(outputs_file)

    assert outputs.search_index_name == "polbot-corpus"
    assert outputs.search_endpoint == "https://srch-made-up.search.windows.net"
    assert outputs.foundry_endpoint == "https://aif-made-up.openai.azure.com/"
    assert outputs.embedding_deployment_name == "embed-made-up"


def test_index_settings_come_from_application_yaml() -> None:
    config_file = Path("config/application.yaml")
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))

    settings = load_settings(config_file)

    assert settings.search_analyzer == config["searchAnalyzer"]
    assert settings.embedding_dimensions == config["embeddingDimensions"]


def test_index_command_takes_the_corpus_file_and_the_environment() -> None:
    arguments = parse_arguments(["index", "--in", "build/corpus.jsonl", "--environment", "sandbox"])

    assert arguments.corpus_file == Path("build/corpus.jsonl")
    assert arguments.environment == "sandbox"
