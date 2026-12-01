"""
Shared Pydantic Schemas for PolicyPulse (RAGOps).
Frozen contract between Member A (AI / Data) and Member B (Platform / Infra).
"""
from typing import List, Optional, Dict
from pydantic import BaseModel, Field


class Citation(BaseModel):
    document_id: str = Field(..., description="Unique ID of source document")
    policy_name: str = Field(..., description="Insurance policy name, e.g. Motor, Travel, Home")
    page: int = Field(..., description="Page number of cited policy section")
    section: Optional[str] = Field(default="General", description="Section heading or title")
    snippet: str = Field(..., description="Exact context snippet supporting the answer")
    score: float = Field(..., description="Cosine similarity score from vector retrieval")


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=2, description="User question about insurance policies")
    policy_filter: Optional[str] = Field(None, description="Optional filter: 'Motor', 'Travel', 'Home', 'Health'")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of retrieved chunks")
    use_mock_llm: bool = Field(default=False, description="Simulate LLM response for infrastructure load testing")


class QueryResponse(BaseModel):
    request_id: str = Field(..., description="UUID for tracing across logs & metrics")
    query: str = Field(..., description="Original input query")
    answer: str = Field(..., description="Synthesized answer with in-text citations or abstention")
    citations: List[Citation] = Field(default_factory=list, description="List of source citations")
    abstained: bool = Field(default=False, description="True if system abstained due to insufficient context")
    stage_latencies: Dict[str, float] = Field(
        default_factory=dict,
        description="Latency breakdown in ms: embedding, retrieval, llm, total"
    )
    timestamp: str = Field(..., description="ISO 8601 generation timestamp")


class ChunkMetadata(BaseModel):
    document_id: str
    policy_name: str
    page: int
    section: Optional[str] = "General"
    chunk_index: int
    chunk_hash: str
    doc_hash: str


class IngestionStatus(BaseModel):
    document_id: str
    file_name: str
    total_chunks: int
    status: str  # 'indexed', 'skipped_duplicate', 'failed'
    doc_hash: str
    error_message: Optional[str] = None
