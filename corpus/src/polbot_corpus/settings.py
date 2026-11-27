"""Settings of the corpus tool: keys from `config/application.yaml` and the deployment outputs."""

import json
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CorpusSettings(BaseModel):
    """Settings read once when a command starts; the YAML keys are the camelCase names."""

    model_config = ConfigDict(frozen=True, alias_generator=to_camel, extra="ignore")

    authorization_mode: str
    chunk_size_tokens: int
    chunk_overlap_percent: int
    embedding_dimensions: int
    search_analyzer: str

    @property
    def chunk_overlap_tokens(self) -> int:
        """Return the overlap between two chunks in tokens, rounded down."""
        return self.chunk_size_tokens * self.chunk_overlap_percent // 100


class DeploymentOutputs(BaseModel):
    """The values `index` reads from `.local/outputs.<env>.json`, named as in design §12.2."""

    model_config = ConfigDict(frozen=True, alias_generator=to_camel, extra="ignore")

    search_endpoint: str
    search_index_name: str
    foundry_endpoint: str
    embedding_deployment_name: str


def load_settings(path: Path) -> CorpusSettings:
    """Read the corpus settings from the application config file."""
    return CorpusSettings.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_outputs(path: Path) -> DeploymentOutputs:
    """Read the outputs file of an environment.

    A name occurs in one section only, so the sections `environment`, `foundation` and
    `app` are read as one set of names (design §12.2).
    """
    sections: dict[str, dict[str, object]] = json.loads(path.read_text(encoding="utf-8"))
    names = {name: value for section in sections.values() for name, value in section.items()}
    return DeploymentOutputs.model_validate(names)
