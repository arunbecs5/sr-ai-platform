"""Parser registry — selects the correct parser for a given file type."""
import os
from ai_platform_core.knowledge.parsing.base_parser import (
    DocumentParser, ParsedDocument, SUPPORTED_FORMATS, MAX_FILE_SIZE_MB,
)
from ai_platform_core.knowledge.parsing.pdf_parser import PDFParser
from ai_platform_core.knowledge.parsing.docx_parser import DOCXParser
from ai_platform_core.knowledge.parsing.xlsx_parser import XLSXParser
from ai_platform_core.knowledge.parsing.pptx_parser import PPTXParser
from ai_platform_core.knowledge.parsing.text_parser import TextParser


class ParserRegistry:
    """Manages document parsers and routes files to the correct parser."""

    def __init__(self):
        self._parsers: dict[str, DocumentParser] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        pdf = PDFParser()
        docx = DOCXParser()
        xlsx = XLSXParser()
        pptx = PPTXParser()
        text = TextParser()

        for parser in [pdf, docx, xlsx, pptx, text]:
            for ext in parser.supported_extensions():
                self._parsers[ext] = parser

    def register(self, extension: str, parser: DocumentParser) -> None:
        self._parsers[extension] = parser

    def get_parser(self, filename: str) -> DocumentParser:
        ext = os.path.splitext(filename)[1].lower()
        parser = self._parsers.get(ext)
        if not parser:
            raise ValueError(
                f"Unsupported file type: '{ext}'. "
                f"Supported: {', '.join(sorted(self._parsers.keys()))}"
            )
        return parser

    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        parser = self.get_parser(filename)
        return await parser.parse(file_path, filename)

    def is_supported(self, filename: str) -> bool:
        ext = os.path.splitext(filename)[1].lower()
        return ext in self._parsers

    @staticmethod
    def validate_file(filename: str, file_size: int, content_type: str | None = None) -> list[str]:
        """Validate a file before processing. Returns list of errors (empty = valid)."""
        errors: list[str] = []
        ext = os.path.splitext(filename)[1].lower()

        if ext not in SUPPORTED_FORMATS:
            errors.append(f"Unsupported file type: '{ext}'")

        if content_type and ext in SUPPORTED_FORMATS:
            allowed = SUPPORTED_FORMATS[ext]
            if content_type not in allowed:
                errors.append(f"MIME type mismatch: got '{content_type}', expected {allowed}")

        max_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
        if file_size > max_bytes:
            errors.append(f"File too large: {file_size / 1024 / 1024:.1f}MB (max {MAX_FILE_SIZE_MB}MB)")

        if file_size == 0:
            errors.append("File is empty")

        return errors
