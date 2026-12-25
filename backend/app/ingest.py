"""Reads the policy PDF and splits it into chunks, one chunk per clause.

Fixed size chunks can separate a rule from its exceptions, so the text is split on
the clause numbers instead (for example "4.2 Specific disease waiting period").
"""
import io
import re
from collections import Counter

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from pypdf.errors import PyPdfError

# matches headings like "4. WAITING PERIODS" and "4.2 Specific disease waiting period"
HEADING = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+([A-Z][^.;:]{2,80})$")

# used for very long clauses and for PDFs that have no clause numbers
splitter = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=200)


class BadPdf(Exception):
    """Raised when the PDF cannot be used, the message is shown to the user"""


def read_pages(pdf_bytes: bytes, max_pages: int) -> list[str]:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        if reader.is_encrypted:
            raise BadPdf("This PDF is password protected. Upload an unlocked copy.")
        if len(reader.pages) > max_pages:
            raise BadPdf(f"This PDF has more than {max_pages} pages.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PyPdfError as error:
        raise BadPdf("This file could not be read as a PDF.") from error

    if sum(len(page) for page in pages) < 200:
        raise BadPdf("No text found. This looks like a scanned PDF, which isn't supported yet.")
    return pages


def remove_repeated_lines(pages: list[str]) -> list[list[str]]:
    """Remove headers and footers (lines that are on more than half of the pages)"""
    page_lines = [[line.strip() for line in page.splitlines() if line.strip()] for page in pages]
    if len(pages) < 4:
        return page_lines

    def key(line: str) -> str:
        return re.sub(r"\d+", "#", line)  # "Page 1 of 9" and "Page 2 of 9" should count as the same line

    counts = Counter(k for lines in page_lines for k in {key(line) for line in lines})
    return [[line for line in lines if counts[key(line)] <= len(pages) / 2] for lines in page_lines]


def make_chunks(pages: list[str], document_id: str) -> list[Document]:
    chunks: list[Document] = []
    clause, title = "", "Introduction"

    def save(lines: list[str], page_number: int) -> None:
        text = "\n".join(lines).strip()
        if not text:
            return
        heading = f"{clause} {title}".strip()
        for piece in splitter.split_text(text):
            position = len(chunks)
            chunks.append(
                Document(
                    id=f"{document_id}:{position}",
                    # heading is added to the text so that it is also searched
                    page_content=f"{heading}\n{piece}",
                    metadata={
                        "document_id": document_id,
                        "clause": clause,
                        "title": title,
                        "page": page_number,
                        "position": position,
                    },
                )
            )

    for page_number, lines in enumerate(remove_repeated_lines(pages), start=1):
        current: list[str] = []
        for line in lines:
            match = HEADING.match(line)
            if match:
                save(current, page_number)
                current = []
                clause, title = match.group(1), match.group(2).strip()
            else:
                current.append(line)
        # save at the end of every page so that a chunk has only one page number
        # clause and title stay the same if the clause continues on the next page
        save(current, page_number)

    return chunks
