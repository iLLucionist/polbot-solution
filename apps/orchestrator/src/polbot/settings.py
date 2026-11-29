"""Settings of the orchestrator: one object, read and validated once at startup (design §12.1).

The values come from three places, the later overriding the earlier:
`config/application.yaml` with the prompt files, locally `.local/outputs.<env>.json`,
and environment variables. A value has the same name everywhere, in the spelling of the place:
`searchIndexName` in YAML and JSON, `search_index_name` here, `SEARCH_INDEX_NAME`
in the environment. No other code reads an environment variable or a config file.
"""

import json
import logging
from pathlib import Path
from typing import Any, Literal, Self, cast

import yaml
from openai.types.shared import ReasoningEffort
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, model_validator
from pydantic.alias_generators import to_snake
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from polbot_contracts.channel import Channel

logger = logging.getLogger(__name__)

# How the Teams adapter runs a turn: as a task that outlives the handler, or inside the
# handler (design §6, keuze 10).
TurnExecution = Literal["background", "inline"]

# The log levels `logLevel` may name, as the logging module spells them.
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class UserTexts(BaseModel):
    """The Dutch texts a user sees: the welcome, and one per case of design §5.3 that needs one.

    There are two welcome texts: `welcome` says that every question stands alone, and
    `welcome_with_session` says how long PolBot remembers a conversation (design §5.5).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    welcome: str = Field(min_length=1)
    welcome_with_session: str = Field(min_length=1)
    status: str = Field(min_length=1)
    footer: str = Field(min_length=1)
    insufficient_information: str = Field(min_length=1)
    not_grounded: str = Field(min_length=1)
    blocked_no_text: str = Field(min_length=1)
    blocked_question_too_long: str = Field(min_length=1)
    blocked_unsupported_scope: str = Field(min_length=1)
    blocked_content_filter_input: str = Field(min_length=1)
    blocked_content_filter_output: str = Field(min_length=1)
    unauthorized: str = Field(min_length=1)
    error: str = Field(min_length=1)
    error_output_limit: str = Field(min_length=1)
    new_conversation: str = Field(min_length=1)
    question_as_read: str = Field(min_length=1)


class Settings(BaseSettings):
    """All settings of the orchestrator; created once at startup and passed on.

    Each field also comes from the environment variable of the same name in capitals.
    """

    # application.yaml also holds keys for Bicep and the corpus tool; they are ignored here.
    # A refused start names the fields, not their values: the log must not show the allowlist.
    model_config = SettingsConfigDict(frozen=True, extra="ignore", hide_input_in_errors=True)

    # Who may ask, and through which channel (design §7.3, §5.2). allowed_user_object_ids
    # has no default: a missing list refuses the start, an empty list admits the whole tenant.
    authorization_mode: Literal["static"]
    http_chat_mode: Literal["off", "dev"]
    allowed_channels: tuple[Channel, ...]
    tenant_id: str
    allowed_user_object_ids: tuple[str, ...]
    builder_object_id: str | None = None

    # How the Teams adapter runs a turn; the outcome of the 15-second trial of C00.
    turn_execution: TurnExecution

    # The level of our own log lines (design §17); the SDKs are held back in log_config.py.
    log_level: LogLevel

    # Limits of one turn (design §5.6, §6 keuze 10), of its final message (§5.2) and the
    # validity of a read link (§13.7).
    max_question_chars: PositiveInt
    turn_timeout_seconds: PositiveInt
    final_message_timeout_seconds: PositiveInt
    max_output_tokens: PositiveInt
    source_link_ttl_hours: PositiveInt

    # The follow-up questions below an answer (design §5.4 point 7): at most this many,
    # none with 0, and each at most this many characters long.
    max_follow_up_questions: NonNegativeInt
    max_follow_up_question_chars: PositiveInt

    # Model and retrieval (design §5.2, §17). reasoning_effort is sent only when set; its
    # values are those of the OpenAI SDK, though not every model takes every value (§5.3).
    reasoning_effort: ReasoningEffort = None
    embedding_dimensions: PositiveInt
    search_candidates: PositiveInt
    top_k: PositiveInt
    max_chunks_per_source: PositiveInt

    # The rewrite call of design §5.5. Its reasoning effort has no default: a missing value
    # refuses the start, because the right value is measured (§17, "Wat pas tijdens M0
    # blijkt"). Its output limit is max_output_tokens.
    rewrite_reasoning_effort: ReasoningEffort

    # The session of a conversation (design §5.5): off, or kept in the memory of the
    # replica; how long it stays open after its last turn, and how many turns it keeps.
    conversation_state: Literal["off", "memory"]
    session_timeout_minutes: PositiveInt
    conversation_state_turns: PositiveInt

    # Per environment: endpoints, names and the identity (design §12.1, §12.2). An empty
    # client ID would ask for a system-assigned identity, which gets no token (§6 keuze 7).
    search_endpoint: str
    search_index_name: str
    foundry_endpoint: str
    chat_deployment_name: str
    rewrite_deployment_name: str | None = None
    embedding_deployment_name: str
    storage_blob_endpoint: str
    orchestrator_identity_client_id: str = Field(min_length=1)

    # Texts for the user, the instructions of the grounded prompt (design §5.4), the rules
    # behind them for a question inside a conversation (§5.4 point 2) and the instructions
    # of the rewrite call (§5.5).
    user_texts: UserTexts
    grounded_prompt: str = Field(min_length=1)
    conversation_prompt: str = Field(min_length=1)
    rewrite_prompt: str = Field(min_length=1)

    # Set by Azure: the image tag by Bicep (design §12.1), CONTAINER_APP_NAME and
    # CONTAINER_APP_REPLICA_NAME in every Container App. Outside Azure all three are empty.
    # The replica name is the file name of the audit blob per day (design §15.3).
    image_tag: str | None = None
    container_app_name: str | None = None
    container_app_replica_name: str | None = None

    @property
    def in_container_app(self) -> bool:
        """Return whether the app runs in an Azure Container App."""
        return self.container_app_name is not None

    @property
    def rewrite_deployment(self) -> str:
        """Return the deployment of the rewrite call: its own when set, else the chat deployment.

        Design §5.5: while `rewriteModel` is the chat model, it is the same deployment.
        """
        return self.rewrite_deployment_name or self.chat_deployment_name

    @property
    def welcome_text(self) -> str:
        """Return the welcome text that fits `conversationState` (design §5.5)."""
        if self.conversation_state == "memory":
            return self.user_texts.welcome_with_session
        return self.user_texts.welcome

    @model_validator(mode="after")
    def refuse_dev_chat_mode_in_container_app(self) -> Self:
        """Refuse `httpChatMode=dev` in a Container App: /v1/chat would answer without a token."""
        if self.http_chat_mode == "dev" and self.in_container_app:
            raise ValueError("httpChatMode=dev is refused inside a Container App")
        return self

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Let an environment variable override the values from the files; read no .env file.

        The values from the files arrive as arguments (`init_settings`).
        """
        return (env_settings, init_settings)


class LocalEnvironment(BaseSettings):
    """The environment whose outputs file the app reads; set only on a workstation."""

    environment: str | None = None


def snake_case_keys(values: dict[str, Any]) -> dict[str, Any]:
    """Return the values with every key in snake_case, also the keys of nested mappings."""
    return {
        to_snake(key): snake_case_keys(cast(dict[str, Any], value))
        if isinstance(value, dict)
        else value
        for key, value in values.items()
    }


def read_application_config(path: Path) -> dict[str, Any]:
    """Read `application.yaml` into values keyed by field name."""
    return snake_case_keys(yaml.safe_load(path.read_text(encoding="utf-8")))


def read_outputs(path: Path) -> dict[str, Any]:
    """Read an outputs file into values keyed by field name.

    A name occurs in one section only, so the sections `environment`, `foundation`
    and `app` are read as one set of names (design §12.2).
    """
    sections: dict[str, dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    names = {name: value for section in sections.values() for name, value in section.items()}
    return snake_case_keys(names)


def load_settings(config_file: Path, prompts_folder: Path, outputs_folder: Path) -> Settings:
    """Read the config file, the prompts, the outputs of `ENVIRONMENT` if set, and the environment.

    The prompts folder holds `grounded-answer.md`, `conversation-context.md` and
    `rewrite-question.md`.

    Raises:
        pydantic.ValidationError: When a value is missing or invalid, or the
            combination is refused.
    """
    # The files first; on a workstation the outputs file adds the values Bicep sets in Azure.
    values = read_application_config(config_file)
    values["grounded_prompt"] = (prompts_folder / "grounded-answer.md").read_text(encoding="utf-8")
    values["conversation_prompt"] = (prompts_folder / "conversation-context.md").read_text(
        encoding="utf-8"
    )
    values["rewrite_prompt"] = (prompts_folder / "rewrite-question.md").read_text(encoding="utf-8")
    environment = LocalEnvironment().environment
    if environment is not None:
        values |= read_outputs(outputs_folder / f"outputs.{environment}.json")

    # Environment variables override both, then everything is validated at once.
    return Settings(**values)


def log_allowlist_size(settings: Settings) -> None:
    """Log the number of object IDs on the allowlist, never the IDs (design §7.3).

    An empty list admits every user of the tenant, so it is logged as a warning.
    """
    count = len(settings.allowed_user_object_ids)
    if count == 0:
        logger.warning("allowlist is empty: every user in the tenant may ask")
    else:
        logger.info("allowlist holds %d object IDs", count)
