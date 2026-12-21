from pathlib import PurePosixPath

import pytest

from pixfeather.errors import PixfeatherError
from pixfeather.sources import choose_output_folder, find_sources, name_outputs


def list_names(*names: str) -> dict[str, str]:
    outputs = name_outputs([PurePosixPath(name) for name in names])
    return {source.as_posix(): output.as_posix() for source, output in outputs.items()}


def test_names_are_kept_without_collision():
    assert list_names("a/photo.jpg", "b/photo.png") == {
        "a/photo.jpg": "a/photo",
        "b/photo.png": "b/photo",
    }


def test_colliding_names_receive_their_extension():
    assert list_names("photo.jpg", "Photo.PNG", "other.jpg") == {
        "photo.jpg": "photo-jpg",
        "Photo.PNG": "Photo-png",
        "other.jpg": "other",
    }


def test_new_names_do_not_collide_either():
    names = list_names("photo.jpg", "photo.JPG", "photo.png", "photo-png.webp")

    assert names["photo-png.webp"] == "photo-png"
    assert len({name.casefold() for name in names.values()}) == 4


def test_only_visible_images_outside_the_output_are_found(photos):
    for name in ("a.JPG", "b.txt", "._c.jpg", "sub/d.png", "web/e.webp", ".cache/f.png"):
        (photos / name).parent.mkdir(exist_ok=True)
        (photos / name).touch()

    sources = find_sources(photos, photos / "web")

    assert [source.relative_path.as_posix() for source in sources] == ["a.JPG", "sub/d.png"]


def test_output_folder_is_next_to_the_originals(photos):
    assert choose_output_folder(photos, None) == photos.parent / "photos-web"


def test_output_cannot_contain_the_originals(photos):
    for output in (photos, photos.parent, photos / "sub" / ".."):
        with pytest.raises(PixfeatherError):
            choose_output_folder(photos, output)
