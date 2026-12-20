
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps

import os

# Use a custom Tesseract path if configured.
# Otherwise, use Tesseract from the system PATH.
tesseract_path = os.getenv("TESSERACT_CMD")

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path


def extract_text_from_image(image_path: str) -> str:
    """
    Extract printed text from an image using Tesseract OCR.
    Supports JPG, JPEG, PNG and WEBP.
    """

    path = Path(image_path)

    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    allowed_extensions = {".jpg", ".jpeg", ".png", ".webp"}

    if path.suffix.lower() not in allowed_extensions:
        raise ValueError("Unsupported image format.")

    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGB")

            extracted_text = pytesseract.image_to_string(
                image,
                config="--oem 3 --psm 6"
            )

        extracted_text = extracted_text.strip()

        if not extracted_text:
            raise ValueError(
                "No readable text found in this image."
            )

        return extracted_text

    except Exception as error:
        raise RuntimeError(
            f"Image OCR failed: {error}"
        ) from error
