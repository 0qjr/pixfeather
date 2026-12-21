import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePath

from pixfeather.errors import PixfeatherError

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass(frozen=True)
class Source:
    path: Path
    relative_path: PurePath
    output_stem: PurePath


def choose_output_folder(folder: Path, chosen: Path | None) -> Path:
    folder = folder.resolve()
    output = chosen.resolve() if chosen else folder.with_name(f"{folder.name}-web")
    if folder.is_relative_to(output):
        raise PixfeatherError("error_output_contains_source", output=output)
    return output


def find_sources(folder: Path, output: Path) -> list[Source]:
    folder = folder.resolve()
    relative_paths = [path.relative_to(folder) for path in list_images(folder, output)]
    stems = name_outputs(relative_paths)
    return [Source(folder / path, path, stems[path]) for path in relative_paths]


def list_images(folder: Path, excluded_folder: Path) -> list[Path]:
    images = []
    for current, folder_names, file_names in os.walk(folder):
        location = Path(current)
        folder_names[:] = [
            name
            for name in folder_names
            if not name.startswith(".") and location / name != excluded_folder
        ]
        images.extend(
            location / name
            for name in file_names
            if not name.startswith(".") and Path(name).suffix.lower() in IMAGE_EXTENSIONS
        )
    return sorted(images)


def name_outputs(paths: list[Path]) -> dict[Path, Path]:
    uses = Counter(build_key(path.with_suffix("")) for path in paths)
    names = {path: path.with_suffix("") for path in paths if is_alone(path, uses)}
    taken = {build_key(name) for name in names.values()}
    for path in paths:
        if path not in names:
            names[path] = find_free_name(path, taken)
            taken.add(build_key(names[path]))
    return names


def is_alone(path: Path, uses: Counter[str]) -> bool:
    return uses[build_key(path.with_suffix(""))] == 1


def build_key(path: Path) -> str:
    return path.as_posix().casefold()


def find_free_name(path: Path, taken: set[str]) -> Path:
    base = f"{path.stem}-{path.suffix[1:].lower()}"
    candidate = path.with_name(base)
    number = 2
    while build_key(candidate) in taken:
        candidate = path.with_name(f"{base}-{number}")
        number += 1
    return candidate
