"""Minimal examples: generic LLM prompt types and facial recognition contracts."""

from ai_services.interfaces import LLMService
from ai_services.models import PromptRequest, PromptResponse


class StubLLM(LLMService):
    async def generate_text(self, request: PromptRequest) -> PromptResponse:
        return PromptResponse(
            text=f"echo:{request.prompt[:80]}",
            model_used="stub",
            tokens_used=0,
            finish_reason="stop",
        )


# FacialRecognitionService is abstract; real implementations live in infrastructure.

if __name__ == "__main__":
    import asyncio

    async def main() -> None:
        llm = StubLLM()
        out = await llm.generate_text(PromptRequest(prompt="Hello"))
        print(out.text)

    asyncio.run(main())
