"""The model adapter: one streamed call to the Responses API of Azure OpenAI (design §5.3)."""

from collections.abc import AsyncGenerator

from openai import AsyncOpenAI, BadRequestError, OpenAIError, omit
from openai.types.responses import ResponseFormatTextConfigParam, ResponseTextConfigParam
from openai.types.shared import ReasoningEffort
from openai.types.shared_params import Reasoning

from polbot.generation.generator import GenerationError, GenerationEvent, Prompt
from polbot.generation.platform_signals import (
    filtered_question_end,
    is_filtered_question,
    translate_event,
)


class ResponsesGenerator:
    """Streams the answer of one chat deployment through the Responses API.

    The client comes ready with its address and token, so this class knows nothing
    of Azure credentials. With a text format the model writes JSON that matches it
    (Structured Outputs); without one it writes plain text.
    """

    def __init__(
        self,
        client: AsyncOpenAI,
        deployment: str,
        max_output_tokens: int,
        reasoning_effort: ReasoningEffort,
        text_format: ResponseFormatTextConfigParam | None = None,
    ) -> None:
        """Keep the client, deployment, output limit, reasoning effort and text format."""
        self.client = client
        self.deployment = deployment
        self.max_output_tokens = max_output_tokens
        self.reasoning_effort: ReasoningEffort = reasoning_effort
        self.text_format = text_format

    async def stream(self, prompt: Prompt) -> AsyncGenerator[GenerationEvent]:
        """Yield the text deltas of the answer and then exactly one `GenerationEnd`.

        The API stream is opened with `async with`: when the reader closes this generator
        halfway, the stream closes and the connection to the model is released (design §5.2).

        Raises:
            GenerationError: When the call fails for a reason that is no platform signal.
        """
        # Every call carries the output limit (design §5.3, §5.6). The reasoning effort and
        # the text format go only when configured. store=False: the platform does not keep
        # the response for later retrieval, which it does for 30 days by default (design §5.3).
        reasoning = Reasoning(effort=self.reasoning_effort) if self.reasoning_effort else omit
        text = ResponseTextConfigParam(format=self.text_format) if self.text_format else omit
        try:
            stream = await self.client.responses.create(
                model=self.deployment,
                instructions=prompt.instructions,
                input=prompt.message,
                max_output_tokens=self.max_output_tokens,
                reasoning=reasoning,
                text=text,
                store=False,
                stream=True,
            )
            async with stream:
                async for event in stream:
                    translated = translate_event(event)
                    if translated is not None:
                        yield translated

        # A question the content filter stops is refused before any text (design §5.3).
        except BadRequestError as error:
            if not is_filtered_question(error):
                raise GenerationError(f"the model refused the call, code {error.code}") from error
            yield filtered_question_end(error)
        except OpenAIError as error:
            raise GenerationError(f"the model call failed: {type(error).__name__}") from error
