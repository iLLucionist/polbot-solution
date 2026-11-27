"""Settings of the corpus tool: the keys it needs from `config/application.yaml`."""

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

    @property
    def chunk_overlap_tokens(self) -> int:
        """Return the overlap between two chunks in tokens, rounded down."""
        return self.chunk_size_tokens * self.chunk_overlap_percent // 100


def load_settings(path: Path) -> CorpusSettings:
    """Read the corpus settings from the application config file."""
    return CorpusSettings.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
