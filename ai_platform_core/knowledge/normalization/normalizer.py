"""Content normalizer — cleans extracted text for consistent processing."""
import re
from ai_platform_core.knowledge.parsing.base_parser import ParsedDocument, ParsedSection


class ContentNormalizer:
    """Cleans and normalizes parsed document content."""

    def normalize(self, doc: ParsedDocument) -> ParsedDocument:
        """Normalize all sections in a parsed document."""
        normalized = []
        for section in doc.sections:
            cleaned = self._normalize_section(section)
            if cleaned.content.strip():
                normalized.append(cleaned)

        # Re-index
        for i, section in enumerate(normalized):
            section.index = i

        doc.sections = normalized
        return doc

    def _normalize_section(self, section: ParsedSection) -> ParsedSection:
        content = section.content
        content = self._normalize_whitespace(content)
        content = self._normalize_encoding(content)
        content = self._remove_excessive_newlines(content)
        content = content.strip()

        return ParsedSection(
            index=section.index,
            content=content,
            section_type=section.section_type,
            title=section.title.strip() if section.title else None,
            page_number=section.page_number,
            metadata=section.metadata,
        )

    @staticmethod
    def _normalize_whitespace(text: str) -> str:
        # Replace tabs with spaces
        text = text.replace("\t", "  ")
        # Collapse multiple spaces (but preserve newlines)
        text = re.sub(r"[^\S\n]+", " ", text)
        return text

    @staticmethod
    def _normalize_encoding(text: str) -> str:
        # Replace common unicode characters
        replacements = {
            "\u2018": "'", "\u2019": "'",  # smart quotes
            "\u201c": '"', "\u201d": '"',
            "\u2013": "-", "\u2014": "--",  # dashes
            "\u2026": "...",  # ellipsis
            "\u00a0": " ",  # non-breaking space
            "\ufffd": "",  # replacement character
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text

    @staticmethod
    def _remove_excessive_newlines(text: str) -> str:
        return re.sub(r"\n{3,}", "\n\n", text)
