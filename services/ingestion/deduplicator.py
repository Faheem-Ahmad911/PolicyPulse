"""
Document & Chunk Deduplication Engine using SHA-256 Hashes.
Prevents duplicate indexing in Qdrant and tracks file changes.
"""
import hashlib
import os
from typing import Set


class DeduplicationEngine:
    def __init__(self):
        self.seen_doc_hashes: Set[str] = set()
        self.seen_chunk_hashes: Set[str] = set()

    @staticmethod
    def compute_file_hash(file_path: str) -> str:
        """Computes SHA-256 hash of an entire file."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def compute_text_hash(text: str) -> str:
        """Computes SHA-256 hash of a string chunk."""
        return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()

    def is_document_duplicate(self, doc_hash: str) -> bool:
        """Checks if the document has already been processed in this session."""
        if doc_hash in self.seen_doc_hashes:
            return True
        self.seen_doc_hashes.add(doc_hash)
        return False

    def is_chunk_duplicate(self, chunk_hash: str) -> bool:
        """Checks if the chunk content has already been seen."""
        if chunk_hash in self.seen_chunk_hashes:
            return True
        self.seen_chunk_hashes.add(chunk_hash)
        return False
