"""
Automated RAG Evaluation Pipeline using Ragas.
Evaluates:
- Answer Relevancy, Faithfulness, Context Precision, Context Recall, Answer Correctness
- Separate Abstention Accuracy for unanswerable and irrelevant questions
- End-to-end Latency from application instrumentation
"""
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pandas as pd
from datasets import Dataset
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from ragas import evaluate

load_dotenv()
from ragas.metrics import (
    answer_correctness,
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)

DATASET_PATH = Path(__file__).parent / "dataset" / "evaluation_50_queries.json"
RESULTS_DIR = Path(__file__).parent / "results"
API_URL = os.getenv("API_URL", "http://localhost:8000/api/v1/query")


def load_dataset(path: Path) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def query_rag_api(question: str, top_k: int = 5) -> Dict[str, Any]:
    import time
    for attempt in range(1, 5):
        with httpx.Client(timeout=180.0) as client:
            resp = client.post(
                API_URL,
                json={"query": question, "top_k": top_k, "use_mock_llm": False},
            )
            if resp.status_code in (429, 502, 503, 504) and attempt < 4:
                time.sleep(10 * attempt)
                continue
            resp.raise_for_status()
            return resp.json()


def run_evaluation(top_k: int = 5, output_prefix: str = "baseline") -> Dict[str, Any]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    items = load_dataset(DATASET_PATH)

    answerable_records = []
    abstention_records = []
    latencies_ms = []

    print(f"[*] Running evaluation on {len(items)} questions (top_k={top_k})...")
    for idx, item in enumerate(items, start=1):
        res = query_rag_api(item["question"], top_k=top_k)
        total_ms = res.get("stage_latencies", {}).get("total_ms", 0.0)
        latencies_ms.append(total_ms)

        if item["should_abstain"]:
            abstention_records.append({
                "id": item["id"],
                "category": item["category"],
                "question": item["question"],
                "abstained": res["abstained"],
                "correct_abstention": res["abstained"] is True,
                "latency_ms": total_ms,
            })
        else:
            contexts = [c["snippet"] for c in res.get("citations", [])]
            answerable_records.append({
                "question": item["question"],
                "answer": res["answer"],
                "contexts": contexts if contexts else [""],
                "ground_truth": item["reference_answer"],
            })

        if idx % 10 == 0:
            print(f"[+] Processed {idx}/{len(items)} questions...")

    # 1. Abstention Accuracy
    abstention_df = pd.DataFrame(abstention_records)
    abstention_acc = float(abstention_df["correct_abstention"].mean()) if not abstention_df.empty else 0.0
    unanswerable_acc = float(
        abstention_df[abstention_df["category"] == "unanswerable"]["correct_abstention"].mean()
    ) if not abstention_df.empty else 0.0
    irrelevant_acc = float(
        abstention_df[abstention_df["category"] == "irrelevant"]["correct_abstention"].mean()
    ) if not abstention_df.empty else 0.0

    # 2. Ragas Evaluation on answerable questions
    ragas_dataset = Dataset.from_list(answerable_records)
    judge_llm = ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        temperature=0.0,
    )
    judge_embeddings = HuggingFaceEmbeddings(
        model_name=os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5")
    )
    ragas_result = evaluate(
        ragas_dataset,
        metrics=[
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
            answer_correctness,
        ],
        llm=judge_llm,
        embeddings=judge_embeddings,
    )

    scores = dict(ragas_result)
    avg_latency_s = (sum(latencies_ms) / len(latencies_ms)) / 1000.0 if latencies_ms else 0.0

    summary = {
        "config": output_prefix,
        "top_k": top_k,
        "faithfulness": round(float(scores.get("faithfulness", 0.0)), 4),
        "answer_relevancy": round(float(scores.get("answer_relevancy", 0.0)), 4),
        "context_precision": round(float(scores.get("context_precision", 0.0)), 4),
        "context_recall": round(float(scores.get("context_recall", 0.0)), 4),
        "answer_correctness": round(float(scores.get("answer_correctness", 0.0)), 4),
        "abstention_accuracy_overall": round(abstention_acc, 4),
        "abstention_accuracy_unanswerable": round(unanswerable_acc, 4),
        "abstention_accuracy_irrelevant": round(irrelevant_acc, 4),
        "avg_latency_s": round(avg_latency_s, 3),
    }

    summary_path = RESULTS_DIR / f"{output_prefix}_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    ragas_result.to_pandas().to_csv(RESULTS_DIR / f"{output_prefix}_ragas_details.csv", index=False)
    abstention_df.to_csv(RESULTS_DIR / f"{output_prefix}_abstention_details.csv", index=False)

    print("\n" + "=" * 60)
    print(f" Evaluation Summary ({output_prefix})")
    print("=" * 60)
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print("=" * 60)
    return summary


if __name__ == "__main__":
    top_k_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    prefix_arg = sys.argv[2] if len(sys.argv) > 2 else "baseline"
    run_evaluation(top_k=top_k_arg, output_prefix=prefix_arg)
