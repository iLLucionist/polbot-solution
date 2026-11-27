"""Settings of the orchestrator: one object, read from the environment at startup."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings read once at startup and passed to `create_app`.

    Each field comes from the environment variable of the same name in capitals.
    """

    model_config = SettingsConfigDict(frozen=True)

    # Azure sets CONTAINER_APP_NAME in every Container App, so outside Azure it is empty.
    container_app_name: str | None = None

    @property
    def in_container_app(self) -> bool:
        """Return whether the app runs in an Azure Container App."""
        return self.container_app_name is not None
