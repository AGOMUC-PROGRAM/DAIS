"""Page-level offline fallback for PDFs without usable embedded text."""

import hashlib
import io
from pathlib import Path
import sys
from urllib.request import urlopen

from pypdf import PdfReader

DATA = Path(sys.prefix)


def readable(value):
    return (
        sum(c.isalnum() for c in value) >= 3
        and "\ufffd" not in value
        and "(cid:" not in value
    )


def read_pdf(data, pages):
    import pypdfium2
    import tesserocr

    pdf = PdfReader(io.BytesIO(data))
    if pdf.is_encrypted or len(pdf.pages) > 80:
        raise ValueError("Choose an unencrypted PDF of up to 80 pages.")
    parts = []
    for index, page in enumerate(pdf.pages):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if not readable(text):
            with pypdfium2.PdfDocument(data) as document:
                source = document[index]
                scale = min(3.5, 4000 / max(source.get_size()))
                bitmap = source.render(scale=scale)
                with tesserocr.PyTessBaseAPI(
                    path=str(DATA), lang="eng+hin", psm=tesserocr.PSM.AUTO
                ) as api:
                    api.SetImage(bitmap.to_pil())
                    text = api.GetUTF8Text()
            pages.append(index + 1)
            if not readable(text):
                raise ValueError(
                    f"Page {index+1} is unreadable after OCR. Check the scan."
                )
        parts.append(text)
    return "\n\n".join(parts)
