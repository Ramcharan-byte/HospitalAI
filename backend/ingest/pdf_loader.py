
from pathlib import Path
import re

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


# PDF chunking configuration
CHUNK_SIZE = 800
CHUNK_OVERLAP = 120


def clean_pdf_text(text: str) -> str:
    """
    Clean unnecessary whitespace while preserving
    meaningful line breaks and document structure.
    """

    if not text:
        return ""

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove null characters
    text = text.replace("\x00", "")

    # Normalize tabs and repeated horizontal spaces
    text = re.sub(r"[ \t]+", " ", text)

    # Remove spaces around line breaks
    text = re.sub(r" *\n *", "\n", text)

    # Limit excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def load_and_split_pdf(file_path: str):

    path = Path(file_path)

    # 1. Validate file
    if not path.exists():
        raise FileNotFoundError(
            f"PDF not found: {path}"
        )

    if not path.is_file():
        raise ValueError(
            "The supplied path is not a file."
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError(
            "Only PDF files are supported."
        )

    if path.stat().st_size == 0:
        raise ValueError(
            "The uploaded PDF is empty."
        )

    print(f"Processing PDF: {path.name}", flush=True)

    # 2. Load PDF page by page
    try:
        loader = PyPDFLoader(str(path))
        documents = loader.load()

    except Exception as error:
        raise ValueError(
            f"Unable to read PDF. It may be corrupted "
            f"or password-protected. Details: {error}"
        ) from error

    if not documents:
        raise ValueError(
            "No pages could be extracted from this PDF."
        )

    # 3. Clean and validate extracted pages
    valid_documents = []
    empty_pages = []

    for document in documents:

        page_number = document.metadata.get("page", 0)

        cleaned_text = clean_pdf_text(
            document.page_content
        )

        if not cleaned_text:
            empty_pages.append(page_number)
            continue

        document.page_content = cleaned_text

        # Preserve source and page metadata
        document.metadata["source"] = str(path.resolve())
        document.metadata["page"] = page_number

        valid_documents.append(document)

    # 4. Detect PDFs with no extractable text
    if not valid_documents:
        raise ValueError(
            "No readable text was extracted. "
            "This PDF may contain scanned images. "
            "OCR support will be added through the image loader."
        )

    # 5. Split extracted text into chunks
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        add_start_index=True,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]
    )

    chunks = splitter.split_documents(valid_documents)

    # 6. Validate generated chunks
    valid_chunks = []

    for chunk in chunks:

        chunk.page_content = clean_pdf_text(
            chunk.page_content
        )

        if not chunk.page_content:
            continue

        chunk.metadata["source"] = str(path.resolve())

        valid_chunks.append(chunk)

    if not valid_chunks:
        raise ValueError(
            "Text was extracted, but no usable chunks were generated."
        )

    # 7. Print extraction report (not the document contents)
    print("\n========== PDF EXTRACTION REPORT ==========")
    print(f"Filename: {path.name}")
    print(f"Total PDF pages: {len(documents)}")
    print(f"Pages with extracted text: {len(valid_documents)}")
    print(f"Empty or unreadable pages: {len(empty_pages)}")
    print(f"Total generated chunks: {len(valid_chunks)}")

    if empty_pages:
        print(
            "Pages requiring inspection (zero-based):",
            empty_pages
        )

    print("===========================================\n")

    return valid_chunks
