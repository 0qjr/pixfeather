import json
import re
import string
from html.parser import HTMLParser
from importlib.resources import files
from pathlib import Path

import pytest
from PIL import Image

from pixfeather import __version__
from pixfeather.cli import main


def list_files(folder: Path) -> list[str]:
    paths = [path for path in folder.rglob("*") if path.is_file()]
    return sorted(path.relative_to(folder).as_posix() for path in paths)


@pytest.fixture
def web(photos: Path) -> Path:
    return photos.parent / "photos-web"


def test_folder_is_converted_without_touching_originals(photos, web, save_image, capsys):
    save_image("photo.jpg")
    save_image("photo.png")
    save_image("trip/beach.png")
    before = {name: (photos / name).read_bytes() for name in list_files(photos)}

    assert main([str(photos), "--max-width", "50", "--lang", "en"]) == 0

    assert {name: (photos / name).read_bytes() for name in list_files(photos)} == before
    assert list_files(web) == ["photo-jpg.webp", "photo-png.webp", "trip/beach.webp"]
    assert Image.open(web / "photo-jpg.webp").size == (50, 25)
    report = capsys.readouterr().out.splitlines()
    assert report[0].split() == ["File", "Result", "Before", "After", "Saved"]
    assert re.match(r"Total +webp +[\d.]+ kB +[\d.]+ k?B +\d+%$", report[4])


def test_corrupted_image_does_not_stop_the_others(photos, web, save_image, capsys):
    save_image("good.png")
    (photos / "broken.jpg").write_bytes(b"not an image")

    assert main([str(photos), "--lang", "fr"]) == 1
    assert list_files(web) == ["good.webp"]
    assert "échec : image illisible ou corrompue" in capsys.readouterr().out


def test_heavier_result_is_reported(photos, save_image, capsys):
    save_image("tiny.jpg", quality=5)

    assert main([str(photos), "--quality", "100", "--lang", "en"]) == 0
    line = capsys.readouterr().out.splitlines()[1]
    assert re.search(r"-\d+%  heavier than the original$", line)


def test_dry_run_gives_real_sizes_without_writing(photos, web, save_image, capsys):
    save_image("photo.png")
    main([str(photos), "--dry-run", "--html", "--lang", "en"])
    announced = capsys.readouterr().out.splitlines()

    assert not web.exists()
    main([str(photos), "--lang", "en"])
    assert capsys.readouterr().out.splitlines()[:-1] == announced[:-1]


def test_default_quality_depends_on_the_format(photos, web, save_image):
    save_image("photo.png")

    main([str(photos), "--format", "webp,avif"])
    main([str(photos), "--format", "webp", "--quality", "80", "--output", str(web / "webp")])
    main([str(photos), "--format", "avif", "--quality", "60", "--output", str(web / "avif")])

    for kind in ("webp", "avif"):
        expected = (web / kind / f"photo.{kind}").read_bytes()
        assert (web / f"photo.{kind}").read_bytes() == expected


def test_existing_files_are_kept_without_force(photos, web, save_image, capsys):
    save_image("photo.png")
    web.mkdir()
    (web / "photo.webp").write_bytes(b"mine")

    assert main([str(photos), "--lang", "en"]) == 0
    assert "already exists, not replaced" in capsys.readouterr().out
    assert (web / "photo.webp").read_bytes() == b"mine"
    assert main([str(photos), "--force"]) == 0
    assert Image.open(web / "photo.webp").size == (200, 100)
    assert list_files(web) == ["photo.webp"]


def test_unwritable_result_is_reported(photos, web, save_image, capsys):
    save_image("photo.png")
    (web / "photo.webp").mkdir(parents=True)

    assert main([str(photos), "--force", "--lang", "en"]) == 1
    assert "the file cannot be written" in capsys.readouterr().out
    assert list_files(web) == []


class AddressReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def test_several_widths_and_picture_tags(photos, web, save_image, capsys):
    save_image("my photo & co.png")
    arguments = [str(photos), "--widths", "400,50,100", "--format", "webp,avif", "--html"]

    assert main([*arguments, "--lang", "en"]) == 0

    assert list_files(web) == [
        *(f"my photo & co-{width}.{kind}" for width in (100, 200, 50) for kind in ("avif", "webp")),
        "pictures.html",
    ]
    reader = AddressReader()
    reader.feed((web / "pictures.html").read_text(encoding="utf-8"))
    names = [tag for tag, _ in reader.tags]
    assert names == ["picture", "source", "source", "img"]
    assert reader.tags[1][1] == {
        "type": "image/avif",
        "srcset": ", ".join(f"my%20photo%20%26%20co-{w}.avif {w}w" for w in (50, 100, 200)),
        "sizes": "100vw",
    }
    assert reader.tags[3][1] == {
        "src": "my%20photo%20%26%20co-200.webp",
        "alt": "",
        "width": "200",
        "height": "100",
        "loading": "lazy",
    }
    totals = [line.split()[1:3] for line in capsys.readouterr().out.splitlines() if "Total" in line]
    assert totals == [[kind, width] for kind in ("webp", "avif") for width in ("50", "100", "400")]
    assert main(arguments) == 2


@pytest.mark.parametrize(
    "arguments",
    [
        ["--quality", "0"],
        ["--quality", "101"],
        ["--max-width", "-5"],
        ["--widths", "480,"],
        ["--widths", "480", "--max-width", "200"],
        ["--format", "gif"],
    ],
)
def test_invalid_options_are_refused(photos, arguments):
    with pytest.raises(SystemExit) as error:
        main([str(photos), *arguments])
    assert error.value.code == 2


def test_missing_or_empty_folder_is_explained(photos, capsys):
    assert main([str(photos / "gone"), "--lang", "en"]) == 2
    assert main([str(photos), "--lang", "en"]) == 2
    assert re.search(r"Folder not found.*\nNo JPEG, PNG or WebP", capsys.readouterr().err)


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out == f"pixfeather {__version__}\n"


def test_languages_have_the_same_messages():
    english, french = (
        json.loads((files("pixfeather") / "locales" / f"{language}.json").read_text("utf-8"))
        for language in ("en", "fr")
    )

    assert english.keys() == french.keys()
    for key, message in english.items():
        assert list_fields(message) == list_fields(french[key])


def list_fields(message: str) -> set[str | None]:
    return {field for _, field, _, _ in string.Formatter().parse(message)} - {None}
