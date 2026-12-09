"""
Automated RAG evaluation pipeline (brief §7).

1. Sends every question in dataset/evaluation_50_queries.json to the running
   PolicyPulse API, exactly as a user would, and stores each response in
   results/<prefix>_responses.jsonl. The run resumes from that file if it is
   interrupted, so no question is asked twice.
2. Scores the 40 answerable questions with Ragas: faithfulness, answer
   relevancy, context precision, context recall and answer correctness.
3. Scores the 10 unanswerable/irrelevant questions on abstention accuracy,
   and the 40 answerable ones on false-abstention rate.
4. Reports latency from the API's own stage_latencies (application
   instrumentation), not from the client.

Usage:
  python evaluation/evaluate_ragas.py [top_k] [prefix]
Environment:
  API_URL           query endpoint (default http://localhost:8000/api/v1/query)
  JUDGE_PROVIDER    gemini | groq (default: gemini if GEMINI_API_KEY is set)
  JUDGE_MODEL       judge model (default gemini-3.5-flash-lite / openai/gpt-oss-20b)
  EVAL_QUERY_DELAY_S  pause between API questions (default 2)
  EVAL_MAX_WORKERS    concurrent Ragas judge calls (default 4)
"""
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pandas as pd
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DATASET_PATH = Path(__file__).parent / "dataset" / "evaluation_50_queries.json"
RESULTS_DIR = Path(__file__).parent / "results"
API_URL = os.getenv("API_URL", "http://localhost:8000/api/v1/query")
ABSTENTION = "I cannot find sufficient information in the policy wording to answer your question."
METRICS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall", "answer_correctness"]


def load_dataset(path: Path = DATASET_PATH) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def query_rag_api(question: str, top_k: int = 5) -> Dict[str, Any]:
    """POST one question; retries 429/5xx with backoff. Returns the JSON body or an error record."""
    last_error = ""
    for attempt in range(1, 6):
        try:
            with httpx.Client(timeout=180.0) as client:
                resp = client.post(API_URL, json={"query": question, "top_k": top_k, "use_mock_llm": False})
            if resp.status_code == 200:
                return resp.json()
            last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
            if resp.status_code not in (429, 502, 503, 504):
                break
        except httpx.HTTPError as exc:
            last_error = f"{type(exc).__name__}: {exc}"
        time.sleep(15 * attempt)
    return {"error": last_error}


def is_abstention(res: Dict[str, Any]) -> bool:
    """Same rule as the API: the flag, or an answer that starts with the abstention sentence."""
    return bool(res.get("abstained")) or str(res.get("answer", "")).strip().startswith(ABSTENTION)


def collect_responses(items: List[Dict[str, Any]], top_k: int, cache_path: Path) -> Dict[str, Dict[str, Any]]:
    """Ask every question once; reuse answers already stored in cache_path."""
    done: Dict[str, Dict[str, Any]] = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if "error" not in record["response"]:
                done[record["id"]] = record["response"]
    delay = float(os.getenv("EVAL_QUERY_DELAY_S", "2"))
    todo = [item for item in items if item["id"] not in done]
    print(f"[*] {len(done)} answers cached, {len(todo)} questions to ask {API_URL} (top_k={top_k})")
    with cache_path.open("a", encoding="utf-8") as cache:
        for n, item in enumerate(todo, start=1):
            res = query_rag_api(item["question"], top_k=top_k)
            cache.write(json.dumps({"id": item["id"], "response": res}, ensure_ascii=False) + "\n")
            cache.flush()
            done[item["id"]] = res
            status = "ERROR " + res["error"] if "error" in res else (
                "abstained" if is_abstention(res) else f"{len(res.get('citations', []))} citations")
            print(f"[{n}/{len(todo)}] {item['id']}: {status}")
            time.sleep(delay)
    return done


def judge_models():
    """Judge LLM and embeddings for Ragas (OpenAI-compatible endpoints)."""
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_openai import ChatOpenAI

    provider = os.getenv("JUDGE_PROVIDER") or ("gemini" if os.getenv("GEMINI_API_KEY") else "groq")
    if provider == "gemini":
        model = os.getenv("JUDGE_MODEL", "gemini-3.5-flash-lite")
        llm = ChatOpenAI(model=model, api_key=os.environ["GEMINI_API_KEY"], temperature=0,
                         base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                         max_retries=6, timeout=120)
    else:
        model = os.getenv("JUDGE_MODEL", os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"))
        llm = ChatOpenAI(model=model, api_key=os.environ["GROQ_API_KEY"], temperature=0,
                         base_url="https://api.groq.com/openai/v1", max_retries=6, timeout=120)
    embeddings = HuggingFaceEmbeddings(model_name=os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5"))
    return llm, embeddings, f"{provider}:{model}"


def nanmean(values) -> float | None:
    clean = [float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    return round(sum(clean) / len(clean), 4) if clean else None


def percentile(values: List[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, math.ceil(pct / 100 * len(ordered)) - 1))
    return ordered[index]


def run_ragas(records: List[Dict[str, Any]]) -> tuple[pd.DataFrame, str]:
    from ragas import EvaluationDataset, RunConfig, evaluate
    from ragas.metrics import (answer_correctness, answer_relevancy, context_precision,
                               context_recall, faithfulness)

    llm, embeddings, judge_name = judge_models()
    # One generated question per answer: the judge endpoint does not support n>1 completions
    answer_relevancy.strictness = 1
    dataset = EvaluationDataset.from_list([
        {"user_input": r["question"], "response": r["answer"],
         "retrieved_contexts": r["contexts"] or [""], "reference": r["reference"]}
        for r in records
    ])
    run_config = RunConfig(max_workers=int(os.getenv("EVAL_MAX_WORKERS", "4")),
                           max_retries=10, max_wait=90, timeout=240)
    result = evaluate(dataset, metrics=[faithfulness, answer_relevancy, context_precision,
                                        context_recall, answer_correctness],
                      llm=llm, embeddings=embeddings, run_config=run_config)
    scores = result.to_pandas()
    for column in ("id", "category", "abstained", "total_ms"):
        scores[column] = [r[column] for r in records]
    return scores, judge_name


def run_evaluation(top_k: int = 5, output_prefix: str = "baseline") -> Dict[str, Any]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    items = load_dataset()
    started = time.time()
    responses = collect_responses(items, top_k, RESULTS_DIR / f"{output_prefix}_responses.jsonl")

    answerable, abstention_rows, latencies_ms, errors = [], [], [], []
    for item in items:
        res = responses[item["id"]]
        if "error" in res:
            errors.append({"id": item["id"], "error": res["error"]})
            continue
        total_ms = float(res.get("stage_latencies", {}).get("total_ms", 0.0))
        latencies_ms.append(total_ms)
        abstained = is_abstention(res)
        if item["should_abstain"]:
            abstention_rows.append({"id": item["id"], "category": item["category"], "question": item["question"],
                                    "abstained": abstained, "api_abstained_flag": bool(res.get("abstained")),
                                    "correct_abstention": abstained, "answer": res.get("answer", ""),
                                    "latency_ms": total_ms})
        else:
            answerable.append({"id": item["id"], "category": item["category"], "question": item["question"],
                               "answer": res.get("answer", ""),
                               # Same label the generator sees: "[Source n; policy, page ...]"
                               "contexts": [f"{c['policy_name']}, page {c['page']}: {c['snippet']}"
                                            for c in res.get("citations", [])],
                               "reference": item["reference_answer"], "abstained": abstained,
                               "total_ms": total_ms})

    abstention_df = pd.DataFrame(abstention_rows)

    def accuracy(category: str | None = None) -> float | None:
        if abstention_df.empty:
            return None
        frame = abstention_df if category is None else abstention_df[abstention_df["category"] == category]
        return round(float(frame["correct_abstention"].mean()), 4) if not frame.empty else None

    print(f"[*] Scoring {len(answerable)} answerable questions with Ragas...")
    scores, judge_name = run_ragas(answerable)
    by_category = {
        category: {metric: nanmean(group[metric]) for metric in METRICS} | {"n": int(len(group))}
        for category, group in scores.groupby("category")
    }

    summary = {
        "config": output_prefix,
        "top_k": top_k,
        "api_url": API_URL,
        "judge": judge_name,
        "generator_model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        "embedding_model": os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5"),
        "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "questions": len(items),
        "api_errors": len(errors),
        **{metric: nanmean(scores[metric]) for metric in METRICS},
        "metric_valid_counts": {metric: int(scores[metric].notna().sum()) for metric in METRICS},
        "abstention_accuracy_overall": accuracy(),
        "abstention_accuracy_unanswerable": accuracy("unanswerable"),
        "abstention_accuracy_irrelevant": accuracy("irrelevant"),
        "false_abstention_rate_answerable": round(sum(r["abstained"] for r in answerable) / len(answerable), 4)
        if answerable else None,
        "avg_latency_s": round(sum(latencies_ms) / len(latencies_ms) / 1000, 3) if latencies_ms else None,
        "p50_latency_s": round(percentile(latencies_ms, 50) / 1000, 3),
        "p95_latency_s": round(percentile(latencies_ms, 95) / 1000, 3),
        "by_category": by_category,
        "errors": errors,
        "wall_time_s": round(time.time() - started, 1),
    }

    with open(RESULTS_DIR / f"{output_prefix}_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    scores.to_csv(RESULTS_DIR / f"{output_prefix}_ragas_details.csv", index=False)
    abstention_df.to_csv(RESULTS_DIR / f"{output_prefix}_abstention_details.csv", index=False)

    print("\n" + "=" * 60)
    print(f" Evaluation summary ({output_prefix})")
    print("=" * 60)
    for key, value in summary.items():
        if key not in ("by_category", "errors"):
            print(f"  {key}: {value}")
    print("=" * 60)
    return summary


if __name__ == "__main__":
    top_k_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    prefix_arg = sys.argv[2] if len(sys.argv) > 2 else "baseline"
    run_evaluation(top_k=top_k_arg, output_prefix=prefix_arg)
