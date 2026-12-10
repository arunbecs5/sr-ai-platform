"""Document chunking strategies for vector indexing."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ai_platform_core.knowledge.parsing.base_parser import ParsedDocument, ParsedSection


class ChunkStrategy(str, Enum):
    FIXED = "fixed"
    RECURSIVE = "recursive"
    HEADING = "heading"


@dataclass
class Chunk:
    index: int
    content: str
    token_count: int
    document_id: str = ""
    page_number: int | None = None
    section_title: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class DocumentChunker:
    """Splits parsed documents into chunks for embedding and indexing."""

    def __init__(
        self,
        strategy: ChunkStrategy = ChunkStrategy.RECURSIVE,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        max_chunk_tokens: int = 1024,
    ):
        self._strategy = strategy
        self._chunk_size = chunk_size
        self._overlap = chunk_overlap
        self._max_tokens = max_chunk_tokens

    def chunk(self, doc: ParsedDocument, document_id: str = "") -> list[Chunk]:
        if self._strategy == ChunkStrategy.HEADING:
            return self._heading_chunk(doc, document_id)
        elif self._strategy == ChunkStrategy.FIXED:
            return self._fixed_chunk(doc, document_id)
        else:
            return self._recursive_chunk(doc, document_id)

    def _recursive_chunk(self, doc: ParsedDocument, document_id: str) -> list[Chunk]:
        """Split by paragraphs, then sentences, then words to fit chunk size."""
        chunks: list[Chunk] = []
        idx = 0

        for section in doc.sections:
            section_chunks = self._split_text(
                section.content,
                page_number=section.page_number,
                section_title=section.title,
            )
            for text in section_chunks:
                chunks.append(Chunk(
                    index=idx,
                    content=text,
                    token_count=_estimate_tokens(text),
                    document_id=document_id,
                    page_number=section.page_number,
                    section_title=section.title,
                ))
                idx += 1

        return chunks

    def _fixed_chunk(self, doc: ParsedDocument, document_id: str) -> list[Chunk]:
        """Fixed-size chunks with overlap based on character count."""
        full_text = doc.full_text
        char_size = self._chunk_size * 4  # rough chars per token
        overlap_chars = self._overlap * 4
        chunks: list[Chunk] = []
        idx = 0
        start = 0

        while start < len(full_text):
            end = start + char_size
            text = full_text[start:end].strip()
            if text:
                chunks.append(Chunk(
                    index=idx,
                    content=text,
                    token_count=_estimate_tokens(text),
                    document_id=document_id,
                ))
                idx += 1
            start = end - overlap_chars
            if start >= len(full_text):
                break

        return chunks

    def _heading_chunk(self, doc: ParsedDocument, document_id: str) -> list[Chunk]:
        """Group content by headings into chunks."""
        chunks: list[Chunk] = []
        idx = 0
        current_title: str | None = None
        current_parts: list[str] = []
        current_page: int | None = None

        for section in doc.sections:
            if section.section_type.value == "heading":
                # Flush previous heading group
                if current_parts:
                    text = "\n".join(current_parts)
                    for sub in self._split_text(text, current_page, current_title):
                        chunks.append(Chunk(
                            index=idx, content=sub,
                            token_count=_estimate_tokens(sub),
                            document_id=document_id,
                            page_number=current_page,
                            section_title=current_title,
                        ))
                        idx += 1

                current_title = section.title or section.content
                current_parts = [section.content]
                current_page = section.page_number
            else:
                current_parts.append(section.content)
                if not current_page:
                    current_page = section.page_number

        # Flush last group
        if current_parts:
            text = "\n".join(current_parts)
            for sub in self._split_text(text, current_page, current_title):
                chunks.append(Chunk(
                    index=idx, content=sub,
                    token_count=_estimate_tokens(sub),
                    document_id=document_id,
                    page_number=current_page,
                    section_title=current_title,
                ))
                idx += 1

        return chunks

    def _split_text(
        self, text: str,
        page_number: int | None = None,
        section_title: str | None = None,
    ) -> list[str]:
        """Recursively split text to fit within chunk size."""
        if _estimate_tokens(text) <= self._chunk_size:
            return [text] if text.strip() else []

        # Try splitting by paragraphs
        parts = text.split("\n\n")
        if len(parts) > 1:
            return self._merge_splits(parts)

        # Try splitting by sentences
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        if len(sentences) > 1:
            return self._merge_splits(sentences)

        # Last resort: split by words
        words = text.split()
        target_words = self._chunk_size * 3 // 4  # rough words per chunk
        result = []
        for i in range(0, len(words), target_words):
            chunk_text = " ".join(words[i:i + target_words])
            if chunk_text.strip():
                result.append(chunk_text)
        return result

    def _merge_splits(self, parts: list[str]) -> list[str]:
        """Merge small splits together to reach target chunk size."""
        merged: list[str] = []
        current: list[str] = []
        current_tokens = 0

        for part in parts:
            part = part.strip()
            if not part:
                continue
            part_tokens = _estimate_tokens(part)

            if current_tokens + part_tokens > self._chunk_size and current:
                merged.append("\n\n".join(current))
                # Keep overlap
                overlap_text = current[-1] if current else ""
                current = [overlap_text, part] if _estimate_tokens(overlap_text) <= self._overlap else [part]
                current_tokens = sum(_estimate_tokens(c) for c in current)
            else:
                current.append(part)
                current_tokens += part_tokens

        if current:
            merged.append("\n\n".join(current))

        return merged
