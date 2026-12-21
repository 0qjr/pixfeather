from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image

SaveImage = Callable[..., Path]


@pytest.fixture
def photos(tmp_path: Path) -> Path:
    folder = tmp_path / "photos"
    folder.mkdir()
    return folder


@pytest.fixture
def save_image(photos: Path) -> SaveImage:
    def save(name: str, image: Image.Image | None = None, **options: object) -> Path:
        path = photos / name
        path.parent.mkdir(parents=True, exist_ok=True)
        (image or Image.effect_noise((200, 100), 60).convert("RGB")).save(path, **options)
        return path

    return save
