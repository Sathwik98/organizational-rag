"""Chunking service — structure-aware + recursive splitting.

Pipeline step 6 (after graph upsert, before embedding).

Strategy:
1. Respect markdown headers as structural boundaries
2. Recursive character splitting within oversized sections
3. Overlap between adjacent chunks
4. One document-level summary chunk with is_summary=True
"""

from __future__ import annotations

import re

import tiktoken

from organizational_rag.config import settings
from organizational_rag.domain.models.document import Chunk, EnrichedDocument


class ChunkingService:
    """Split enriched document text into overlapping chunks."""

    def __init__(self) -> None:
        self._tokenizer = tiktoken.get_encoding("cl100k_base")
        self._chunk_size = settings.chunk_size
        self._chunk_overlap = settings.chunk_overlap
        self._min_chunk_size = settings.min_chunk_size

    def chunk(self, enriched: EnrichedDocument) -> list[Chunk]:
        """Produce chunks from an enriched document."""
        chunks: list[Chunk] = []

        # 1) Summary chunk (is_summary=True)
        summary_chunk = Chunk(
            chunk_id=f"{enriched.document_id}__summary",
            document_id=enriched.document_id,
            text=enriched.summary,
            chunk_index=0,
            is_summary=True,
            metadata=self._build_metadata(enriched, is_summary=True),
        )
        chunks.append(summary_chunk)

        # 2) Split text by markdown headers, then recursively within sections
        sections = self._split_by_headers(enriched.parsed_text)
        chunk_index = 1

        for section_text in sections:
            section_chunks = self._recursive_split(section_text)
            for ch_text in section_chunks:
                if self._token_count(ch_text) < self._min_chunk_size:
                    continue
                chunks.append(Chunk(
                    chunk_id=f"{enriched.document_id}__chunk_{chunk_index}",
                    document_id=enriched.document_id,
                    text=ch_text,
                    chunk_index=chunk_index,
                    is_summary=False,
                    metadata=self._build_metadata(enriched, is_summary=False),
                ))
                chunk_index += 1

        return chunks

    # ------------------------------------------------------------------
    # Splitting
    # ------------------------------------------------------------------

    @staticmethod
    def _split_by_headers(text: str) -> list[str]:
        """Split on markdown headers (lines starting with #)."""
        # Split by lines that are headers, keeping the header with its content
        sections = re.split(r"\n(?=#{1,6}\s)", text)
        return [s.strip() for s in sections if s.strip()]

    def _recursive_split(self, text: str) -> list[str]:
        """Split text recursively: paragraphs → sentences → words."""
        if self._token_count(text) <= self._chunk_size:
            return [text]

        # Try paragraph splits
        paragraphs = text.split("\n\n")
        if len(paragraphs) > 1:
            return self._merge_with_overlap(paragraphs)

        # Try sentence splits
        sentences = re.split(r"(?<=[.!?])\s+", text)
        if len(sentences) > 1:
            return self._merge_with_overlap(sentences)

        # Fallback: hard token split
        return self._hard_split(text)

    def _merge_with_overlap(self, segments: list[str]) -> list[str]:
        """Merge segments into chunks with overlap."""
        chunks: list[str] = []
        current = ""
        for seg in segments:
            seg_tokens = self._token_count(seg)

            if self._token_count(current) + seg_tokens <= self._chunk_size:
                current = (current + "\n\n" + seg).strip() if current else seg
            else:
                if current:
                    chunks.append(current)
                # If a single segment exceeds chunk_size, split it further
                if seg_tokens > self._chunk_size:
                    chunks.extend(self._recursive_split(seg))
                    current = ""
                else:
                    # Add overlap from end of previous chunk
                    overlap_text = self._extract_overlap(current) if current else ""
                    current = overlap_text + seg if overlap_text else seg

        if current and self._token_count(current) >= self._min_chunk_size:
            chunks.append(current)

        return chunks

    def _hard_split(self, text: str) -> list[str]:
        """Split by token count as last resort."""
        tokens = self._tokenizer.encode(text)
        chunks: list[str] = []
        for i in range(0, len(tokens), self._chunk_size - self._chunk_overlap):
            chunk_tokens = tokens[i:i + self._chunk_size]
            chunk_text = self._tokenizer.decode(chunk_tokens)
            if self._token_count(chunk_text) >= self._min_chunk_size:
                chunks.append(chunk_text)
        return chunks

    def _extract_overlap(self, text: str) -> str:
        """Extract overlap text from the end of a chunk."""
        tokens = self._tokenizer.encode(text)
        if len(tokens) <= self._chunk_overlap:
            return text + "\n\n"
        overlap_tokens = tokens[-self._chunk_overlap:]
        return self._tokenizer.decode(overlap_tokens) + "\n\n"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _token_count(self, text: str) -> int:
        return len(self._tokenizer.encode(text))

    @staticmethod
    def _build_metadata(enriched: EnrichedDocument, *, is_summary: bool) -> dict:
        meta = enriched.metadata.model_dump()
        meta["document_type"] = enriched.document_type
        meta["namespace"] = enriched.namespace
        meta["is_summary"] = is_summary
        return meta
