import os
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path, PurePath

from PIL import Image

from pixfeather.convert import DEFAULT_QUALITIES, encode_image, load_image, resize_image
from pixfeather.errors import PixfeatherError
from pixfeather.sources import Source

MAXIMUM_WORKERS = 8


@dataclass(frozen=True)
class Settings:
    formats: tuple[str, ...]
    quality: int | None
    maximum_width: int | None
    widths: tuple[int, ...]
    is_dry_run: bool
    replaces_files: bool


@dataclass(frozen=True)
class Output:
    relative_path: PurePath
    format: str
    width: int
    height: int
    size: int
    already_existed: bool = False


@dataclass(frozen=True)
class Result:
    source: Source
    original_size: int = 0
    original_width: int = 0
    outputs: list[Output] = field(default_factory=list)
    problem: PixfeatherError | None = None


def convert_sources(
    sources: list[Source],
    output_folder: Path,
    settings: Settings,
    report_progress: Callable[[int, int], None],
) -> list[Result]:
    executor = ThreadPoolExecutor(min(MAXIMUM_WORKERS, os.cpu_count() or 1))
    try:
        tasks = {
            executor.submit(convert_source, source, output_folder, settings): position
            for position, source in enumerate(sources)
        }
        results = {}
        for done_count, task in enumerate(as_completed(tasks), start=1):
            results[tasks[task]] = task.result()
            report_progress(done_count, len(sources))
        return [results[position] for position in range(len(sources))]
    finally:
        executor.shutdown(cancel_futures=True)


def convert_source(source: Source, output_folder: Path, settings: Settings) -> Result:
    outputs: list[Output] = []
    try:
        image = load_image(source.path)
        for width in choose_widths(image.width, settings):
            resized = resize_image(image, width)
            for image_format in settings.formats:
                path = build_output_path(source, width, image_format, settings)
                outputs.append(
                    convert_version(resized, path, image_format, output_folder, settings)
                )
    except PixfeatherError as error:
        return Result(source, outputs=outputs, problem=error)
    return Result(source, source.path.stat().st_size, image.width, outputs)


def choose_widths(original_width: int, settings: Settings) -> list[int]:
    requested: Iterable[int] = settings.widths or (settings.maximum_width or original_width,)
    return sorted({min(width, original_width) for width in requested})


def build_output_path(
    source: Source, width: int, image_format: str, settings: Settings
) -> PurePath:
    suffix = f"-{width}" if settings.widths else ""
    return source.output_stem.with_name(f"{source.output_stem.name}{suffix}.{image_format}")


def convert_version(
    image: Image.Image,
    relative_path: PurePath,
    image_format: str,
    output_folder: Path,
    settings: Settings,
) -> Output:
    path = output_folder / relative_path
    if path.exists() and not settings.replaces_files:
        size = path.stat().st_size
        return Output(relative_path, image_format, *image.size, size, already_existed=True)
    content = encode_image(image, image_format, settings.quality or DEFAULT_QUALITIES[image_format])
    if not settings.is_dry_run:
        write_file(path, content)
    return Output(relative_path, image_format, *image.size, len(content))


def write_file(path: Path, content: bytes) -> None:
    temporary_path = path.with_name(f".{path.name}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path.write_bytes(content)
        temporary_path.replace(path)
    except OSError as error:
        temporary_path.unlink(missing_ok=True)
        raise PixfeatherError("write_failed", details=error.strerror) from error
