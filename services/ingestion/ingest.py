"""
Main Ingestion Pipeline Runner.
Orchestrates PDF parsing, token chunking, deduplication, and Qdrant vector indexing.
"""
import os
import sys
import time

# Ensure project root is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from services.ingestion.parser import PolicyDocumentParser
from services.ingestion.chunker import PolicyChunker
from services.ingestion.indexer import PolicyIndexer


def run_ingestion(recreate_collection: bool = False):
    start_time = time.time()
    current_dir = os.path.dirname(os.path.abspath(__file__))
    policies_dir = os.path.join(current_dir, "..", "..", "data", "raw_policies")

    print("=" * 60)
    print(" PolicyPulse Offline Ingestion Pipeline (RAGOps)")
    print("=" * 60)

    # 1. Parse PDFs
    parser = PolicyDocumentParser(policies_dir)
    pages = parser.parse_all()

    if not pages:
        print("[!] No policy documents found or extracted. Please check data/raw_policies.")
        return

    # 2. Chunking
    chunker = PolicyChunker(chunk_size=512, overlap_pct=0.10)
    chunks = chunker.chunk_all(pages)
    print(f"[✓] Created {len(chunks)} text chunks from {len(pages)} pages.")

    # 3. Indexing & Vectorization
    indexer = PolicyIndexer(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", 6333)),
        collection_name=os.getenv("QDRANT_COLLECTION_NAME", "ubl_insurance_policies")
    )

    if recreate_collection:
        indexer.init_collection(recreate=True)

    result = indexer.index_chunks(chunks, policies_dir)
    elapsed = time.time() - start_time

    print("=" * 60)
    print(f" Ingestion Complete in {elapsed:.2f} seconds!")
    print(f" -> Newly Indexed Chunks: {result['indexed']}")
    print(f" -> Skipped (Duplicates): {result['skipped']}")
    print("=" * 60)


if __name__ == "__main__":
    recreate = "--recreate" in sys.argv
    run_ingestion(recreate_collection=recreate)
