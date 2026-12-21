from html import escape
from pathlib import PurePath
from urllib.parse import quote

from pixfeather.batch import Output, Result

PICTURES_FILE = "pictures.html"
PREFERRED_FORMATS = ("avif", "webp")
FALLBACK_FORMATS = ("webp", "avif")


def build_pictures(results: list[Result]) -> str:
    return "\n".join(
        build_picture(result.outputs) for result in results if result.outputs and not result.problem
    )


def build_picture(outputs: list[Output]) -> str:
    sources = [
        build_source(image_format, versions)
        for image_format in PREFERRED_FORMATS
        if (versions := select_versions(outputs, image_format))
    ]
    fallback = next(
        versions[-1]
        for image_format in FALLBACK_FORMATS
        if (versions := select_versions(outputs, image_format))
    )
    image = (
        f'  <img src="{build_address(fallback.relative_path)}" alt=""'
        f' width="{fallback.width}" height="{fallback.height}" loading="lazy">'
    )
    return "\n".join(["<picture>", *sources, image, "</picture>", ""])


def select_versions(outputs: list[Output], image_format: str) -> list[Output]:
    versions = [output for output in outputs if output.format == image_format]
    return sorted(versions, key=lambda output: output.width)


def build_source(image_format: str, versions: list[Output]) -> str:
    addresses = ", ".join(
        f"{build_address(version.relative_path)} {version.width}w" for version in versions
    )
    return f'  <source type="image/{image_format}" srcset="{addresses}" sizes="100vw">'


def build_address(path: PurePath) -> str:
    return escape(quote(path.as_posix(), safe="/"))
