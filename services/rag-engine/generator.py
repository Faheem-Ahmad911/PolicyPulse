"""Grounded Groq generation with explicit abstention behavior."""
import asyncio
import logging
import os
import re

import httpx

logger = logging.getLogger("policypulse.generator")

ABSTENTION = "I cannot find sufficient information in the policy wording to answer your question."
MAX_CONTEXT_CHARS = 1500       # per excerpt; keeps each request well inside Groq's 8K tokens/minute
MAX_COMPLETION_TOKENS = 1200
RATE_LIMIT_ATTEMPTS = 2
MAX_RATE_LIMIT_WAIT_S = 12.0


class LLMUnavailable(RuntimeError):
    """The LLM failed or returned no usable answer."""


class LLMRateLimited(LLMUnavailable):
    """Every configured model is rate limited right now."""


class PolicyAnswerGenerator:
    def __init__(self) -> None:
        self.provider = os.getenv("LLM_PROVIDER", "groq").lower()

    async def generate(self, question: str, contexts: list[dict]) -> str:
        """Generate an answer using only retrieved policy context."""
        if not contexts:
            return ABSTENTION
        if self.provider != "groq":
            raise RuntimeError(f"Unsupported LLM_PROVIDER: {self.provider}")
        api_key = os.getenv("GROQ_API_KEY", "")
        if not api_key or api_key == "your_groq_api_key_here":
            raise RuntimeError("GROQ_API_KEY is required when mock generation is disabled")

        context = "\n\n".join(
            f"[Source {i}; {item['policy_name']}, page {item['page']}, section {item['section']}]\n{item['text'][:MAX_CONTEXT_CHARS]}"
            for i, item in enumerate(contexts, start=1)
        )
        system_prompt = (
            "You are PolicyPulse, an assistant that explains UBL Insurers insurance policy wordings.\n"
            "Rules:\n"
            "1. Use only the supplied policy excerpts. Never use outside knowledge or invent figures, limits or terms.\n"
            "2. Cite every factual statement with its source, e.g. [Source 2].\n"
            "3. Answer whatever part of the question the excerpts support. For broad questions "
            "(e.g. 'tell me about home insurance'), summarise the cover, insured perils, exclusions and "
            "conditions that appear in the excerpts.\n"
            "4. If part of the question is not covered by the excerpts (for example how to buy a policy, "
            "prices or premiums), say so in one short sentence and suggest contacting UBL Insurers; "
            "do not guess.\n"
            "5. Prefer excerpts from the policy the user asks about; do not present another policy's "
            "terms as if they belonged to it.\n"
            "6. Be concise and use short paragraphs, bullet lists or a table when it helps.\n"
            "7. Only if none of the excerpts is relevant to the question, reply exactly: "
            f"{ABSTENTION}"
        )
        user_message = f"Question: {question}\n\nPolicy excerpts:\n{context}"
        models = [os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")]
        fallback = os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-120b")
        if fallback and fallback not in models:
            models.append(fallback)

        async with httpx.AsyncClient(timeout=45) as client:
            for model in models:
                answer = await self._complete(client, api_key, model, system_prompt, user_message)
                if answer is not None:
                    return answer
        raise LLMRateLimited("All Groq models are rate limited")

    async def _complete(self, client: httpx.AsyncClient, api_key: str, model: str,
                        system_prompt: str, user_message: str) -> str | None:
        """Call one model. Returns None if it stays rate limited, so the caller can try the next."""
        body = {
            "model": model,
            "temperature": 0,
            # gpt-oss models reason before answering; keep that short so the answer
            # fits in the completion budget (otherwise content comes back empty).
            "reasoning_effort": "low",
            "max_completion_tokens": MAX_COMPLETION_TOKENS,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        }
        for attempt in range(1, RATE_LIMIT_ATTEMPTS + 1):
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
            )
            if response.status_code == 429:
                wait = _retry_after_seconds(response)
                if attempt == RATE_LIMIT_ATTEMPTS or wait > MAX_RATE_LIMIT_WAIT_S:
                    logger.warning("Groq model %s rate limited (retry after %.1fs); trying next model", model, wait)
                    return None
                await asyncio.sleep(wait)
                continue
            response.raise_for_status()
            choice = response.json()["choices"][0]
            answer = (choice["message"].get("content") or "").strip()
            if not answer:
                # Never turn an empty completion into a fake abstention
                raise LLMUnavailable(f"Empty answer from {model} (finish_reason={choice.get('finish_reason')})")
            return answer
        return None


def _retry_after_seconds(response: httpx.Response) -> float:
    """Seconds to wait before retrying, from Groq's headers (e.g. '2', '7.66s', '1m3.5s')."""
    for header in ("retry-after", "x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
        value = response.headers.get(header)
        if not value:
            continue
        match = re.fullmatch(r"(?:(\d+)m)?([\d.]+)s?", value.strip())
        if match:
            return int(match.group(1) or 0) * 60 + float(match.group(2))
    return 5.0
