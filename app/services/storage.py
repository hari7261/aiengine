import base64
import uuid
from pathlib import Path

from app.core.config import get_settings


class LocalStorage:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or get_settings().storage_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    async def save_base64_image(self, data: str) -> Path:
        suffix = ".jpg"
        if data.startswith("data:image/png"):
            suffix = ".png"
        payload = data.split(",", 1)[-1]
        path = self.base_dir / f"{uuid.uuid4()}{suffix}"
        path.write_bytes(base64.b64decode(payload))
        return path
