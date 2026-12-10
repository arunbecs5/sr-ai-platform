"""Base document parser interface and parsed document model."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SectionType(str, Enum):
    TEXT = "text"
    HEADING = "heading"
    TABLE = "table"
    LIST = "list"
    IMAGE = "image"
    CODE = "code"


@dataclass
class ParsedSection:
    index: int
    content: str
    section_type: SectionType = SectionType.TEXT
    title: str | None = None
    page_number: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def token_estimate(self) -> int:
        return max(1, len(self.content) // 4)


@dataclass
class ParsedDocument:
    filename: str
    content_type: str
    sections: list[ParsedSection] = field(default_factory=list)
    page_count: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        return "\n\n".join(s.content for s in self.sections)

    @property
    def total_token_estimate(self) -> int:
        return sum(s.token_estimate for s in self.sections)


# Supported file extensions and their MIME types
SUPPORTED_FORMATS: dict[str, list[str]] = {
    ".pdf": ["application/pdf"],
    ".docx": ["application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
    ".xlsx": ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"],
    ".pptx": ["application/vnd.openxmlformats-officedocument.presentationml.presentation"],
    ".txt": ["text/plain"],
    ".md": ["text/markdown", "text/plain"],
    ".csv": ["text/csv"],
}

MAX_FILE_SIZE_MB = 100
MAX_PAGES = 500


class DocumentParser(ABC):
    """Abstract parser for extracting structured content from documents."""

    @abstractmethod
    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        """Parse a document and return structured sections."""
        ...

    @abstractmethod
    def supported_extensions(self) -> list[str]:
        """Return list of file extensions this parser handles."""
        ...
