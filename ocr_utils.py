import io
import os
from dotenv import load_dotenv
from PIL import Image, ImageOps
import pytesseract

load_dotenv()

tesseract_cmd = os.getenv("TESSERACT_CMD")
if tesseract_cmd:
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def extract_text_from_image(image_bytes: bytes) -> str:
    if not image_bytes:
        return ""

    image = Image.open(io.BytesIO(image_bytes))
    image = ImageOps.exif_transpose(image)

    gray = image.convert("L")
    text = pytesseract.image_to_string(gray)
    return (text or "").strip()