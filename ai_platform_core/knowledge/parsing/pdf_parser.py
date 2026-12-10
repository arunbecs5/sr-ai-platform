"""PDF parser using PyMuPDF."""
try:
    import pymupdf
except ImportError:
    import fitz as pymupdf  # fallback for older installs

from ai_platform_core.knowledge.parsing.base_parser import (
    DocumentParser, ParsedDocument, ParsedSection, SectionType,
)


class PDFParser(DocumentParser):
    """Extracts text and structure from PDF files using PyMuPDF."""

    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        doc = pymupdf.open(file_path)
        page_count = len(doc)

        # Handle encrypted PDFs
        if doc.is_encrypted:
            # Try empty password (covers "owner-password only" PDFs)
            if not doc.authenticate(""):
                doc.close()
                raise ValueError(
                    f"PDF is password-protected and cannot be opened: {filename}. "
                    "Please upload an unprotected version."
                )

        sections: list[ParsedSection] = []
        idx = 0

        for page_num in range(page_count):
            page = doc[page_num]

            # Try structured extraction first, fall back to plain text
            try:
                page_sections = self._extract_structured(page, page_num + 1, idx)
            except Exception:
                page_sections = self._extract_plain(page, page_num + 1, idx)

            for s in page_sections:
                if s.content.strip():
                    sections.append(s)
                    idx += 1

        doc.close()

        return ParsedDocument(
            filename=filename,
            content_type="application/pdf",
            sections=sections,
            page_count=page_count,
            metadata={"parser": "pymupdf"},
        )

    def _extract_structured(
        self, page, page_number: int, start_idx: int
    ) -> list[ParsedSection]:
        """Extract with font-size awareness for heading detection."""
        blocks = page.get_text("dict", flags=0)["blocks"]
        sections: list[ParsedSection] = []
        text_parts: list[str] = []
        idx = start_idx

        for block in blocks:
            if block.get("type") != 0:
                continue

            for line in block.get("lines", []):
                spans = line.get("spans", [])
                line_text = "".join(s.get("text", "") for s in spans).strip()
                if not line_text:
                    continue

                max_size = max((s.get("size", 12) for s in spans), default=12)
                is_bold = any("bold" in s.get("font", "").lower() for s in spans)

                if max_size >= 16 or (max_size >= 14 and is_bold):
                    if text_parts:
                        sections.append(ParsedSection(
                            index=idx, content="\n".join(text_parts),
                            section_type=SectionType.TEXT, page_number=page_number,
                        ))
                        idx += 1
                        text_parts = []

                    sections.append(ParsedSection(
                        index=idx, content=line_text,
                        section_type=SectionType.HEADING, title=line_text,
                        page_number=page_number, metadata={"font_size": max_size},
                    ))
                    idx += 1
                else:
                    text_parts.append(line_text)

        if text_parts:
            sections.append(ParsedSection(
                index=idx, content="\n".join(text_parts),
                section_type=SectionType.TEXT, page_number=page_number,
            ))

        return sections

    def _extract_plain(self, page, page_number: int, start_idx: int) -> list[ParsedSection]:
        """Simple plain text extraction — always works."""
        text = page.get_text("text").strip()
        if not text:
            return []
        return [ParsedSection(
            index=start_idx, content=text,
            section_type=SectionType.TEXT, page_number=page_number,
        )]

    def supported_extensions(self) -> list[str]:
        return [".pdf"]
