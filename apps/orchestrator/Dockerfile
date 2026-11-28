# Image of the orchestrator (design §12.4). The build context is the repository
# root, because the one uv.lock is there: az acr build --file apps/orchestrator/Dockerfile .
# No RUN --mount: an ACR quick build may run without BuildKit.

# Python minor version as in .python-version.
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv

# Use the Python of the image, compile on install, copy instead of linking, and
# keep no download cache in the image.
ENV UV_PYTHON_DOWNLOADS=0 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1
WORKDIR /app

# Dependencies first, from the lock file, so a change in the code reuses this layer.
COPY pyproject.toml uv.lock .python-version ./
# The orchestrator depends on the workspace member polbot-contracts: without its
# pyproject.toml, uv sync --frozen reports "Distribution not found".
COPY apps/orchestrator/pyproject.toml apps/orchestrator/
COPY packages/contracts/pyproject.toml packages/contracts/
RUN uv sync --frozen --no-dev --package polbot-orchestrator --no-install-workspace

# Then the orchestrator and the contracts, installed and compiled into the same environment:
# not editable, because the user without root rights cannot write __pycache__ in /app.
COPY packages/contracts/src packages/contracts/src
COPY apps/orchestrator/src apps/orchestrator/src
RUN uv sync --frozen --no-dev --package polbot-orchestrator --no-editable
ENV PATH="/app/.venv/bin:$PATH"

# The application settings and the prompts belong to the release, so they are in the
# image, at the same relative path as in the repository (design §12.1). Environment files are not.
COPY config/application.yaml config/application.yaml
COPY prompts prompts

# Run as a user without root rights; /app stays owned by root, so the app cannot
# change its own code; it may write only outside /app, in its home folder or /tmp.
# Azure access goes through the managed identity, not this user.
RUN useradd --system --uid 10001 --create-home polbot
USER 10001

# Port 8000: the same as the ingress targetPort and the probes in app.bicep.
EXPOSE 8000
CMD ["uvicorn", "polbot.main:create_app_from_environment", "--factory", "--host", "0.0.0.0", "--port", "8000"]
