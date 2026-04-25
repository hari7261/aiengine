from dataclasses import dataclass
from pathlib import Path

import pytesseract
from PIL import Image


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float
    low_confidence: bool = False


class OcrProvider:
    async def extract_text(self, image_path: Path) -> OcrResult:
        raise NotImplementedError


class TesseractOcrProvider(OcrProvider):
    async def extract_text(self, image_path: Path) -> OcrResult:
        try:
            image = Image.open(image_path)
            text = pytesseract.image_to_string(image).strip()
            confidence = 0.75 if text else 0.0
            return OcrResult(text=text, confidence=confidence, low_confidence=confidence < 0.6)
        except Exception:
            return OcrResult(text="", confidence=0.0, low_confidence=True)
