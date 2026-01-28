from pathlib import Path


def load_resume_text(path: str) -> str:
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Resume not found: {file_path}")

    ext = file_path.suffix.lower()
    if ext in {".txt", ".md"}:
        return file_path.read_text(encoding="utf-8")

    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except Exception as exc:
            raise RuntimeError("pypdf is required to parse PDFs. Install project dependencies.") from exc
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    if ext == ".docx":
        try:
            from docx import Document
        except Exception as exc:
            raise RuntimeError("python-docx is required to parse DOCX files. Install project dependencies.") from exc
        doc = Document(str(file_path))
        return "\n".join(p.text for p in doc.paragraphs)

    raise RuntimeError("Unsupported resume format. Use .txt, .pdf, or .docx")
