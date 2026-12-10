"""XLSX parser using openpyxl."""
from openpyxl import load_workbook
from ai_platform_core.knowledge.parsing.base_parser import (
    DocumentParser, ParsedDocument, ParsedSection, SectionType,
)


class XLSXParser(DocumentParser):
    """Extracts data from XLSX spreadsheets."""

    async def parse(self, file_path: str, filename: str) -> ParsedDocument:
        wb = load_workbook(file_path, read_only=True, data_only=True)
        sections: list[ParsedSection] = []
        idx = 0

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]

            # Sheet heading
            sections.append(ParsedSection(
                index=idx,
                content=f"Sheet: {sheet_name}",
                section_type=SectionType.HEADING,
                title=sheet_name,
                metadata={"sheet": sheet_name},
            ))
            idx += 1

            rows: list[str] = []
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) if c is not None else "" for c in row]
                if any(cells):
                    rows.append(" | ".join(cells))

            if rows:
                # First row as header
                header = rows[0] if rows else ""
                body = "\n".join(rows)
                sections.append(ParsedSection(
                    index=idx,
                    content=body,
                    section_type=SectionType.TABLE,
                    metadata={
                        "sheet": sheet_name,
                        "rows": len(rows),
                        "header": header,
                    },
                ))
                idx += 1

        wb.close()

        return ParsedDocument(
            filename=filename,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            sections=sections,
            metadata={"parser": "openpyxl", "sheets": wb.sheetnames},
        )

    def supported_extensions(self) -> list[str]:
        return [".xlsx"]
