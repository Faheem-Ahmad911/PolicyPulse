"""Deterministic response generator for gateway integration and load testing."""
import asyncio
import os


async def generate_mock_answer(query: str) -> str:
    delay_ms = max(0, int(os.getenv("MOCK_LLM_LATENCY_MS", "150")))
    if delay_ms:
        await asyncio.sleep(delay_ms / 1000)
    return (
        "Mock response: the query was received by the PolicyPulse API gateway. "
        "Connect the retrieval and grounded generation pipeline to provide a policy answer."
    )
