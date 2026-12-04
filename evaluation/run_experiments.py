"""
Experimental Evaluation Runner (Section 7.2).
Compares 3 RAG configurations across chunk size, overlap, and top-k:
  - Config A: chunk_size=256, overlap=0%, top_k=3
  - Config B: chunk_size=512, overlap=10%, top_k=5
  - Config C: chunk_size=1024, overlap=20%, top_k=10
"""
import os
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.ingestion.parser import PolicyDocumentParser
from services.ingestion.chunker import PolicyChunker
from services.ingestion.indexer import PolicyIndexer
from evaluation.evaluate_ragas import run_evaluation, RESULTS_DIR

CONFIGS = [
    {"name": "Config_A", "chunk_size": 256, "overlap_pct": 0.00, "top_k": 3},
    {"name": "Config_B", "chunk_size": 512, "overlap_pct": 0.10, "top_k": 5},
    {"name": "Config_C", "chunk_size": 1024, "overlap_pct": 0.20, "top_k": 10},
]


def run_ablation():
    policies_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "raw_policies"))
    parser = PolicyDocumentParser(policies_dir)
    pages = parser.parse_all()

    indexer = PolicyIndexer(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", 6333)),
        collection_name=os.getenv("QDRANT_COLLECTION_NAME", "ubl_insurance_policies"),
    )

    all_summaries = []
    for cfg in CONFIGS:
        print("\n" + "#" * 60)
        print(f" Running {cfg['name']}: chunk={cfg['chunk_size']}, overlap={cfg['overlap_pct']*100:.0f}%, top_k={cfg['top_k']}")
        print("#" * 60)

        chunker = PolicyChunker(chunk_size=cfg["chunk_size"], overlap_pct=cfg["overlap_pct"])
        chunks = chunker.chunk_all(pages)

        indexer.init_collection(recreate=True)
        indexer.index_chunks(chunks, policies_dir)

        summary = run_evaluation(top_k=cfg["top_k"], output_prefix=cfg["name"])
        summary["chunk_size"] = cfg["chunk_size"]
        summary["overlap_pct"] = cfg["overlap_pct"]
        all_summaries.append(summary)

    df = pd.DataFrame(all_summaries)
    out_csv = RESULTS_DIR / "ablation_comparison.csv"
    df.to_csv(out_csv, index=False)
    print(f"\n[✓] Ablation comparison saved to: {out_csv}")
    print(df.to_string(index=False))


if __name__ == "__main__":
    run_ablation()
