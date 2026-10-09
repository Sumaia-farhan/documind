"""Turn an uploaded file into ordered text blocks that keep their source locator.

PDF -> one block per page (1-based page numbers), DOCX -> one block per paragraph or table
(1-based block numbers), TXT -> one block per non-empty line (1-based line numbers).
"""

from dataclasses import dataclass
from pathlib import Path

PARSER_VERSION = "1"
MAX_PDF_PAGES = 100


class ParseError(Exception):
    """A permanent problem with the file itself; retrying will not help."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class Block:
    text: str
    kind: str  # page | paragraph | line
    number: int
    heading: str | None = None


def _normalize(text: str) -> str:
    lines = [" ".join(line.split()) for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(line for line in lines if line)


def parse_pdf(path: Path) -> list[Block]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise ParseError("ENCRYPTED_FILE", "This PDF is password-protected. Upload an unlocked copy.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ParseError("TOO_MANY_PAGES", f"PDFs can have at most {MAX_PDF_PAGES} pages")
        blocks = []
        for i, page in enumerate(reader.pages, start=1):
            text = _normalize(page.extract_text() or "")
            if text:
                blocks.append(Block(text, "page", i))
    except ParseError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as err:
        raise ParseError("UNREADABLE_FILE", "The PDF could not be read") from err
    if not blocks:
        raise ParseError("NO_TEXT", "No text found. Scanned PDFs need OCR, which is not supported yet.")
    return blocks


def parse_docx(path: Path) -> list[Block]:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = docx.Document(str(path))
    except Exception as err:  # python-docx raises several unrelated types for bad files
        raise ParseError("UNREADABLE_FILE", "The DOCX file could not be read") from err

    blocks: list[Block] = []
    heading: str | None = None
    number = 0
    for element in document.element.body.iterchildren():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para = Paragraph(element, document)
            text = _normalize(para.text)
            if not text:
                continue
            number += 1
            style = (para.style.name if para.style is not None else "") or ""
            if style.lower().startswith("heading") or style.lower() == "title":
                heading = text[:200]
            blocks.append(Block(text, "paragraph", number, heading))
        elif tag == "tbl":
            table = Table(element, document)
            rows = [" | ".join(_normalize(c.text) for c in row.cells) for row in table.rows]
            text = "\n".join(r for r in rows if r.strip(" |"))
            if text:
                number += 1
                blocks.append(Block(text, "paragraph", number, heading))
    if not blocks:
        raise ParseError("NO_TEXT", "The document has no text")
    return blocks


def parse_txt(path: Path) -> list[Block]:
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as err:
        raise ParseError("UNREADABLE_FILE", "Text files must be UTF-8 encoded") from err
    blocks = [
        Block(text, "line", i)
        for i, line in enumerate(raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"), start=1)
        if (text := " ".join(line.split()))
    ]
    if not blocks:
        raise ParseError("NO_TEXT", "The file has no text")
    return blocks


PARSERS = {"pdf": parse_pdf, "docx": parse_docx, "txt": parse_txt}


def parse(path: Path, file_type: str) -> list[Block]:
    return PARSERS[file_type](path)
