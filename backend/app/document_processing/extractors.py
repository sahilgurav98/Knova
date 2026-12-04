import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from docx import Document as DocxDocument
import fitz  # PyMuPDF
from PIL import Image
from pptx import Presentation
from ..ai.providers.vision_provider import BaseVisionProvider
from ..utils.resilience import AIServiceError


@dataclass
class ExtractedPage:
    text: str
    page_number: int | None
    section: str | None = None


def _clean_text(text: str) -> str:
    lines = [line.strip() for line in (text or "").splitlines()]
    non_empty = [line for line in lines if line]
    return "\n".join(non_empty)


def extract_document_pages(
    file_path: str,
    file_type: str,
    vision_provider: BaseVisionProvider | None = None,
    batch_size: int = 3,
) -> list[ExtractedPage]:
    ext = file_type.lower().lstrip(".")
    if not os.path.exists(file_path):
        raise AIServiceError("Uploaded file not found on disk.", status_code=400, error_code="FILE_MISSING")

    if ext == "txt":
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            cleaned = _clean_text(f.read())
        return [ExtractedPage(text=cleaned, page_number=1, section="Document")] if cleaned else []

    if ext == "docx":
        doc = DocxDocument(file_path)
        parts: list[str] = []
        current_section = "Document"
        pages: list[ExtractedPage] = []
        for p in doc.paragraphs:
            txt = p.text.strip()
            if not txt:
                continue
            if p.style and p.style.name and "Heading" in p.style.name:
                if parts:
                    pages.append(ExtractedPage(text="\n".join(parts), page_number=len(pages) + 1, section=current_section))
                    parts = []
                current_section = txt
            parts.append(txt)
        for table in doc.tables:
            rows = []
            for row in table.rows:
                rows.append(" | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells))
            if rows:
                parts.append("\n".join(rows))
        if parts:
            pages.append(ExtractedPage(text="\n".join(parts), page_number=len(pages) + 1, section=current_section))
        return pages

    if ext in ("ppt", "pptx"):
        prs = Presentation(file_path)
        pages = []
        for idx, slide in enumerate(prs.slides, start=1):
            slide_lines: list[str] = []
            title = slide.shapes.title.text.strip() if slide.shapes.title and slide.shapes.title.text else f"Slide {idx}"
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        t = para.text.strip()
                        if t:
                            slide_lines.append(t)
                if shape.has_table:
                    for row in shape.table.rows:
                        slide_lines.append(" | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells))
            cleaned = _clean_text("\n".join(slide_lines))
            if cleaned:
                pages.append(ExtractedPage(text=cleaned, page_number=idx, section=title))
        return pages

    if ext == "pdf":
        pdf = fitz.open(file_path)
        try:
            pages = []
            scanned_indices: list[int] = []
            for idx in range(len(pdf)):
                page_num = idx + 1
                raw = _clean_text(pdf[idx].get_text("text"))
                if len(raw) >= 40:
                    pages.append(ExtractedPage(text=raw, page_number=page_num, section=f"Page {page_num}"))
                else:
                    scanned_indices.append(idx)

            if scanned_indices:
                if vision_provider is None:
                    raise AIServiceError(
                        "Scanned PDF pages require a vision provider to extract text.",
                        status_code=400,
                        error_code="VISION_REQUIRED",
                    )
                # Render pixmaps in main thread (PyMuPDF isn't guaranteed thread-safe), then run vision OCR concurrently
                rendered_pages: list[tuple[int, Image.Image]] = []
                for page_idx in scanned_indices:
                    page_num = page_idx + 1
                    pix = pdf[page_idx].get_pixmap(dpi=160)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    rendered_pages.append((page_num, img))

                def _ocr_page(item: tuple[int, Image.Image]) -> ExtractedPage | None:
                    p_num, im = item
                    extracted = _clean_text(
                        vision_provider.extract_from_image(im, page_label=f"PDF Page {p_num}")
                    )
                    if extracted:
                        return ExtractedPage(text=extracted, page_number=p_num, section=f"Scanned Page {p_num}")
                    return None

                workers = max(1, min(batch_size, len(rendered_pages)))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    for result_page in pool.map(_ocr_page, rendered_pages):
                        if result_page is not None:
                            pages.append(result_page)
            pages.sort(key=lambda item: item.page_number or 0)
            return pages
        finally:
            pdf.close()

    if ext in ("png", "jpg", "jpeg"):
        if vision_provider is None:
            raise AIServiceError(
                "Image extraction requires a configured vision provider.",
                status_code=400,
                error_code="VISION_REQUIRED",
            )
        with Image.open(file_path) as img:
            extracted = _clean_text(vision_provider.extract_from_image(img, page_label=os.path.basename(file_path)))
        return [ExtractedPage(text=extracted, page_number=1, section="Image Notes")] if extracted else []

    raise AIServiceError(f"Unsupported file type: {file_type}", status_code=400, error_code="UNSUPPORTED_FILE_TYPE")