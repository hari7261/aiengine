from pathlib import Path

import pytest

from app.services.ocr import OcrProvider, OcrResult


class FakeInvoiceOcrProvider(OcrProvider):
    async def extract_text(self, image_path: Path) -> OcrResult:
        assert image_path.name == "invoice-sample.jpg"
        return OcrResult(text="Invoice diesel 500 paid", confidence=0.8)


@pytest.mark.asyncio
async def test_image_invoice_ocr_interface():
    result = await FakeInvoiceOcrProvider().extract_text(Path("tests/fixtures/invoice-sample.jpg"))

    assert result.text == "Invoice diesel 500 paid"
    assert result.confidence == 0.8
    assert not result.low_confidence
