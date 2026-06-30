"""Parser service — routes by file type, extracts text and structure.

Supports two backends, switchable via config:
- liteparse (default) — from LlamaIndex team, unified API for PDF/DOCX
- pdfplumber — fallback, separate PDF and DOCX handling

All backends are wrapped behind a clean boundary — the rest of the app
never depends on parser-specific APIs.
"""

from __future__ import annotations

import io

from organizational_rag.config import settings
from organizational_rag.domain.models.document import ParsedDocument, SourceDocument


class ParserService:
    """Parse documents into structured text + tables.

    Pipeline step 2: parse first, clean second.
    """

    async def parse(self, source: SourceDocument) -> ParsedDocument:
        """Route to the correct parser based on config and file type."""
        if settings.parser_backend == "liteparse":
            return self._parse_with_liteparse(source)
        return self._parse_with_pdfplumber(source)

    # ------------------------------------------------------------------
    # LiteParse backend
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_with_liteparse(source: SourceDocument) -> ParsedDocument:
        from liteparse import LiteParse
        import tempfile

        suffix = Path(source.file_name).suffix or ".pdf"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(source.raw_bytes)
            tmp_path = tmp.name

        try:
            lp = LiteParse()
            result = lp.parse(tmp_path)
            text = str(result)
        finally:
            Path(tmp_path).unlink(missing_ok=True)

        return ParsedDocument(
            document_id=source.document_id,
            text=text,
            tables=[],
            page_count=0,
        )

    # ------------------------------------------------------------------
    # pdfplumber backend (fallback)
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_with_pdfplumber(source: SourceDocument) -> ParsedDocument:
        if source.mime_type == "application/pdf":
            return ParserService._parse_pdf(source)
        if source.mime_type in (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ):
            return ParserService._parse_docx(source)
        if source.mime_type in ("text/plain", "text/markdown"):
            return ParserService._parse_text(source)
        raise ValueError(f"Unsupported file type: {source.mime_type}")

    @staticmethod
    def _parse_pdf(source: SourceDocument) -> ParsedDocument:
        import pdfplumber

        pages: list[str] = []
        tables: list[dict] = []

        with pdfplumber.open(io.BytesIO(source.raw_bytes)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    pages.append(text)
                page_tables = page.extract_tables()
                for t_idx, table in enumerate(page_tables):
                    tables.append({"page": i, "table_index": t_idx, "rows": table})

        return ParsedDocument(
            document_id=source.document_id,
            text="\n\n".join(pages),
            tables=tables,
            page_count=len(pages),
        )

    @staticmethod
    def _parse_docx(source: SourceDocument) -> ParsedDocument:
        from docx import Document as DocxDocument

        doc = DocxDocument(io.BytesIO(source.raw_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        tables_data: list[dict] = []
        for t_idx, table in enumerate(doc.tables):
            rows = [[cell.text for cell in row.cells] for row in table.rows]
            tables_data.append({"table_index": t_idx, "rows": rows})

        return ParsedDocument(
            document_id=source.document_id,
            text="\n\n".join(paragraphs),
            tables=tables_data,
            page_count=1,
        )

    @staticmethod
    def _parse_text(source: SourceDocument) -> ParsedDocument:
        text = source.raw_bytes.decode("utf-8", errors="replace")
        return ParsedDocument(document_id=source.document_id, text=text, tables=[], page_count=1)


from pathlib import Path  # noqa: E402 — used in _parse_with_liteparse
