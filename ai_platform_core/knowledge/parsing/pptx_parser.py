"""PPTX parser using python-pptx."""
from pptx import Presentation
from ai_platform_core.knowledge.parsing.base_parser import (
    DocumentParser, ParsedDocument, ParsedSection, SectionType,
)


class PPTXParser(DocumentParser):
    """Extracts text from PowerPoint presentations."""

    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        prs = Presentation(file_path)
        sections: list[ParsedSection] = []
        idx = 0

        for slide_num, slide in enumerate(prs.slides, start=1):
            slide_texts: list[str] = []
            slide_title: str | None = None

            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        text = para.text.strip()
                        if not text:
                            continue

                        # First text in title placeholder
                        if shape.shape_id == slide.shapes.title and not slide_title:
                            slide_title = text
                        else:
                            slide_texts.append(text)

                if shape.has_table:
                    table = shape.table
                    rows = []
                    for row in table.rows:
                        cells = [cell.text.strip() for cell in row.cells]
                        rows.append(" | ".join(cells))
                    if rows:
                        sections.append(ParsedSection(
                            index=idx,
                            content="\n".join(rows),
                            section_type=SectionType.TABLE,
                            page_number=slide_num,
                            metadata={"slide": slide_num},
                        ))
                        idx += 1

            # Slide title as heading
            if slide_title:
                sections.append(ParsedSection(
                    index=idx,
                    content=slide_title,
                    section_type=SectionType.HEADING,
                    title=slide_title,
                    page_number=slide_num,
                    metadata={"slide": slide_num},
                ))
                idx += 1

            # Slide body text
            if slide_texts:
                sections.append(ParsedSection(
                    index=idx,
                    content="\n".join(slide_texts),
                    section_type=SectionType.TEXT,
                    page_number=slide_num,
                    metadata={"slide": slide_num},
                ))
                idx += 1

        return ParsedDocument(
            filename=filename,
            content_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            sections=sections,
            page_count=len(prs.slides),
            metadata={"parser": "python-pptx", "slides": len(prs.slides)},
        )

    def supported_extensions(self) -> list[str]:
        return [".pptx"]
