"""Cleaner service — normalizes parsed text.

Pipeline step 3: clean AFTER parsing (order matters —
parsing needs structural signals that cleaning could destroy).
"""

from __future__ import annotations

import re

from organizational_rag.domain.models.document import ParsedDocument


class CleanerService:
    """Normalize parsed document text."""

    async def clean(self, parsed: ParsedDocument) -> ParsedDocument:
        """Apply cleaning rules to parsed text. Append tables as markdown."""
        cleaned_text = self._clean_text(parsed.text)
        table_md = self._tables_to_markdown(parsed.tables)
        if table_md:
            cleaned_text = cleaned_text + "\n\n" + table_md
        return ParsedDocument(
            document_id=parsed.document_id,
            text=cleaned_text,
            tables=parsed.tables,
            page_count=parsed.page_count,
        )

    @staticmethod
    def _tables_to_markdown(tables: list[dict]) -> str:
        """Convert extracted tables to markdown format for chunking/embedding."""
        if not tables:
            return ""
        parts: list[str] = []
        for t in tables:
            rows = t.get("rows", [])
            if not rows:
                continue
            lines: list[str] = []
            # Header row
            header = [str(c) if c else "" for c in rows[0]]
            lines.append("| " + " | ".join(header) + " |")
            lines.append("|" + "|".join("---" for _ in header) + "|")
            # Data rows
            for row in rows[1:]:
                cells = [str(c) if c else "" for c in row]
                lines.append("| " + " | ".join(cells) + " |")
            parts.append("\n".join(lines))
        return "\n\n".join(parts)

    @staticmethod
    def _clean_text(text: str) -> str:
        # Collapse multiple blank lines
        text = re.sub(r"\n{3,}", "\n\n", text)
        # Remove trailing whitespace per line
        text = "\n".join(line.rstrip() for line in text.splitlines())
        # Normalize unicode spaces
        text = text.replace("\xa0", " ")
        # Strip leading/trailing whitespace from whole document
        return text.strip()
