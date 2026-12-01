"""
Token-based Chunker for Insurance Policy Documents.
Supports variable chunk sizes (256, 512, 1024 tokens) and overlap percentages (0%, 10%, 20%).
"""
from typing import List, Dict, Any


class PolicyChunker:
    def __init__(self, chunk_size: int = 512, overlap_pct: float = 0.10):
        """
        chunk_size: approximate tokens (approximated as 4 chars/token or word split)
        overlap_pct: 0.0 to 0.5 (e.g., 0.10 for 10% overlap)
        """
        self.chunk_size = chunk_size
        self.overlap_pct = overlap_pct
        self.overlap_words = int(chunk_size * overlap_pct)

    def chunk_page(self, page_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Splits page text into overlapping word/token windows preserving document metadata.
        """
        text = page_data["text"]
        words = text.split()
        
        if not words:
            return []

        chunks = []
        step = max(1, self.chunk_size - self.overlap_words)
        
        chunk_idx = 0
        for i in range(0, len(words), step):
            chunk_words = words[i : i + self.chunk_size]
            chunk_text = " ".join(chunk_words)

            if len(chunk_text.strip()) < 40:
                continue

            chunks.append({
                "document_id": page_data["document_id"],
                "policy_name": page_data["policy_name"],
                "file_name": page_data["file_name"],
                "page": page_data["page"],
                "section": page_data["section"],
                "chunk_index": chunk_idx,
                "text": chunk_text
            })
            chunk_idx += 1

        return chunks

    def chunk_all(self, pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Chunks all parsed pages."""
        all_chunks = []
        for p in pages:
            page_chunks = self.chunk_page(p)
            all_chunks.extend(page_chunks)
        return all_chunks
