"""
Qdrant Indexer for PolicyPulse.
Embeds text chunks using an open-source model and indexes into Qdrant vector database.
"""
import os
import uuid
from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.http import models
from sentence_transformers import SentenceTransformer
from services.ingestion.deduplicator import DeduplicationEngine


class PolicyIndexer:
    def __init__(
        self,
        qdrant_host: str = "localhost",
        qdrant_port: int = 6333,
        collection_name: str = "ubl_insurance_policies",
        model_name: str = "BAAI/bge-small-en-v1.5",
        batch_size: int = 32
    ):
        self.client = QdrantClient(host=qdrant_host, port=qdrant_port, timeout=30)
        self.collection_name = collection_name
        self.model_name = model_name
        self.batch_size = batch_size
        self.dedup = DeduplicationEngine()

        print(f"[*] Loading embedding model: {model_name}...")
        self.embedder = SentenceTransformer(model_name)
        self.vector_dim = self.embedder.get_sentence_embedding_dimension()
        print(f"[✓] Model loaded. Embedding dimension: {self.vector_dim}")

    def init_collection(self, recreate: bool = False):
        """Ensures Qdrant collection exists with proper schema and indexes."""
        collections = [c.name for c in self.client.get_collections().collections]
        
        if recreate and self.collection_name in collections:
            print(f"[*] Recreating collection: {self.collection_name}")
            self.client.delete_collection(self.collection_name)
            collections.remove(self.collection_name)

        if self.collection_name not in collections:
            print(f"[*] Creating Qdrant collection: {self.collection_name} (dim={self.vector_dim})...")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=self.vector_dim,
                    distance=models.Distance.COSINE
                )
            )
            # Create payload indexes for fast filtering
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="policy_name",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="chunk_hash",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            print(f"[✓] Collection {self.collection_name} initialized.")
        else:
            print(f"[✓] Collection {self.collection_name} already exists.")

    def index_chunks(self, chunks: List[Dict[str, Any]], raw_policies_dir: str) -> Dict[str, Any]:
        """Indexes chunks into Qdrant with deduplication and metadata."""
        self.init_collection(recreate=False)

        # Pre-check existing hashes in Qdrant to prevent duplicate indexing across runs
        existing_hashes = set()
        scroll_result = self.client.scroll(
            collection_name=self.collection_name,
            limit=10000,
            with_payload=["chunk_hash"]
        )[0]
        for pt in scroll_result:
            if pt.payload and "chunk_hash" in pt.payload:
                existing_hashes.add(pt.payload["chunk_hash"])

        print(f"[*] Found {len(existing_hashes)} pre-existing indexed chunks in Qdrant.")

        valid_chunks = []
        skipped_count = 0

        for c in chunks:
            chunk_hash = self.dedup.compute_text_hash(c["text"])
            c["chunk_hash"] = chunk_hash
            
            if chunk_hash in existing_hashes or self.dedup.is_chunk_duplicate(chunk_hash):
                skipped_count += 1
                continue
            
            valid_chunks.append(c)

        print(f"[*] Ingesting {len(valid_chunks)} new chunks (Skipped duplicates: {skipped_count}).")

        if not valid_chunks:
            return {"indexed": 0, "skipped": skipped_count}

        # Batch encode and upload
        total_indexed = 0
        for i in range(0, len(valid_chunks), self.batch_size):
            batch = valid_chunks[i : i + self.batch_size]
            texts = [b["text"] for b in batch]
            embeddings = self.embedder.encode(texts, show_progress_bar=False, normalize_embeddings=True)

            points = []
            for item, emb in zip(batch, embeddings):
                pt_id = str(uuid.uuid4())
                points.append(
                    models.PointStruct(
                        id=pt_id,
                        vector=emb.tolist(),
                        payload=item
                    )
                )

            self.client.upsert(collection_name=self.collection_name, points=points)
            total_indexed += len(points)
            print(f"[+] Upserted batch: {total_indexed}/{len(valid_chunks)} chunks.")

        return {"indexed": total_indexed, "skipped": skipped_count}
