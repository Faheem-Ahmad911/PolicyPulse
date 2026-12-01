"""Grounded Groq generation with explicit abstention behavior."""
import os

import httpx

ABSTENTION = "I cannot find sufficient information in the policy wording to answer your question."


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
            f"[Source {i}; {item['policy_name']}, page {item['page']}, section {item['section']}]\n{item['text']}"
            for i, item in enumerate(contexts, start=1)
        )
        system_prompt = (
            "You answer questions about insurance policy wording. Use only the supplied excerpts. "
            "Do not infer or use outside knowledge. Cite each material statement with [Source N]. "
            f"If the excerpts do not directly support an answer, reply exactly: {ABSTENTION}"
        )
        body = {
            "model": os.getenv("GROQ_MODEL", "llama-3.1-70b-versatile"),
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Question: {question}\n\nPolicy excerpts:\n{context}"},
            ],
        }
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
            )
            response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"].strip()
        return answer or ABSTENTION
