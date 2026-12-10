"""Plain text and markdown parser."""
from ai_platform_core.knowledge.parsing.base_parser import (
    DocumentParser, ParsedDocument, ParsedSection, SectionType,
)


class TextParser(DocumentParser):
    """Parses plain text and markdown files into sections."""

    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        sections: list[ParsedSection] = []
        idx = 0

        # Split by double newlines for paragraphs
        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]

        for para in paragraphs:
            # Detect markdown headings
            if para.startswith("#"):
                lines = para.split("\n", 1)
                heading = lines[0].lstrip("#").strip()
                sections.append(ParsedSection(
                    index=idx,
                    content=heading,
                    section_type=SectionType.HEADING,
                    title=heading,
                ))
                idx += 1
                if len(lines) > 1 and lines[1].strip():
                    sections.append(ParsedSection(
                        index=idx,
                        content=lines[1].strip(),
                        section_type=SectionType.TEXT,
                    ))
                    idx += 1
            elif para.startswith("```"):
                sections.append(ParsedSection(
                    index=idx,
                    content=para,
                    section_type=SectionType.CODE,
                ))
                idx += 1
            else:
                sections.append(ParsedSection(
                    index=idx,
                    content=para,
                    section_type=SectionType.TEXT,
                ))
                idx += 1

        return ParsedDocument(
            filename=filename,
            content_type="text/plain",
            sections=sections,
            metadata={"parser": "text"},
        )

    def supported_extensions(self) -> list[str]:
        return [".txt", ".md", ".csv"]
