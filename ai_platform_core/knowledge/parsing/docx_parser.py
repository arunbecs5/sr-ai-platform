"""DOCX parser using python-docx."""
from docx import Document
from ai_platform_core.knowledge.parsing.base_parser import (
    DocumentParser, ParsedDocument, ParsedSection, SectionType,
)


class DOCXParser(DocumentParser):
    """Extracts text and structure from DOCX files."""

    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        doc = Document(file_path)
        sections: list[ParsedSection] = []
        idx = 0

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            style_name = (para.style.name or "").lower()

            if "heading" in style_name:
                sections.append(ParsedSection(
                    index=idx,
                    content=text,
                    section_type=SectionType.HEADING,
                    title=text,
                    metadata={"style": para.style.name},
                ))
            elif "list" in style_name:
                sections.append(ParsedSection(
                    index=idx,
                    content=text,
                    section_type=SectionType.LIST,
                ))
            else:
                sections.append(ParsedSection(
                    index=idx,
                    content=text,
                    section_type=SectionType.TEXT,
                ))
            idx += 1

        # Extract tables
        for table in doc.tables:
            rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append(" | ".join(cells))

            if rows:
                table_text = "\n".join(rows)
                sections.append(ParsedSection(
                    index=idx,
                    content=table_text,
                    section_type=SectionType.TABLE,
                    metadata={"rows": len(rows), "cols": len(table.columns)},
                ))
                idx += 1

        return ParsedDocument(
            filename=filename,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            sections=sections,
            metadata={"parser": "python-docx"},
        )

    def supported_extensions(self) -> list[str]:
        return [".docx"]
