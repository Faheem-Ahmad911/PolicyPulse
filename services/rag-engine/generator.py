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
        body = {
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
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
