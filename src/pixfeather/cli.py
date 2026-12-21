import argparse
import sys
from collections.abc import Callable, Sequence
from io import TextIOWrapper
from pathlib import Path

from pixfeather import __version__
from pixfeather.batch import Settings, convert_sources, write_file
from pixfeather.convert import MAXIMUM_SIDES
from pixfeather.errors import PixfeatherError
from pixfeather.picture import PICTURES_FILE, build_pictures
from pixfeather.report import format_report
from pixfeather.sources import choose_output_folder, find_sources
from pixfeather.translation import LANGUAGES, detect_system_language, translate

SUCCESS = 0
CONVERSION_FAILED = 1
EXECUTION_ERROR = 2
DEFAULT_QUALITY = 80
SKIPPED_IMAGES = {"animated_image"}


def select_language(arguments: Sequence[str]) -> str:
    parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument("--lang")
    known, _ = parser.parse_known_args(arguments)
    return known.lang if known.lang in LANGUAGES else detect_system_language()


def build_parser(language: str) -> argparse.ArgumentParser:
    def help_for(name: str) -> str:
        return translate(language, f"help_{name}")

    parser = argparse.ArgumentParser(prog="pixfeather", description=help_for("description"))
    parser.add_argument("path", type=Path, help=help_for("path"))
    parser.add_argument("--output", type=Path, help=help_for("output"))
    parser.add_argument(
        "--format",
        type=build_format_reader(language),
        default=("webp",),
        help=help_for("format"),
    )
    parser.add_argument(
        "--quality",
        type=build_number_reader(language, maximum=100),
        default=DEFAULT_QUALITY,
        help=help_for("quality"),
    )
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--max-width", type=build_number_reader(language), help=help_for("max_width"))
    size.add_argument(
        "--widths", type=build_width_reader(language), default=(), help=help_for("widths")
    )
    parser.add_argument("--html", action="store_true", help=help_for("html"))
    parser.add_argument("--dry-run", action="store_true", help=help_for("dry_run"))
    parser.add_argument("--force", action="store_true", help=help_for("force"))
    parser.add_argument("--lang", choices=LANGUAGES, help=help_for("language"))
    parser.add_argument("--version", action="version", version=f"pixfeather {__version__}")
    return parser


def build_format_reader(language: str) -> Callable[[str], tuple[str, ...]]:
    def read_formats(value: str) -> tuple[str, ...]:
        formats = tuple(dict.fromkeys(name.strip().lower() for name in value.split(",")))
        if not set(formats) <= MAXIMUM_SIDES.keys():
            raise argparse.ArgumentTypeError(translate(language, "invalid_format"))
        return formats

    return read_formats


def build_number_reader(
    language: str, maximum: int = max(MAXIMUM_SIDES.values())
) -> Callable[[str], int]:
    def read_number(value: str) -> int:
        if not value.strip().isdecimal() or not 1 <= int(value) <= maximum:
            raise argparse.ArgumentTypeError(
                translate(language, "invalid_number", value=value, maximum=maximum)
            )
        return int(value)

    return read_number


def build_width_reader(language: str) -> Callable[[str], tuple[int, ...]]:
    read_number = build_number_reader(language)
    return lambda value: tuple(sorted(set(map(read_number, value.split(",")))))


def run(language: str, options: argparse.Namespace) -> int:
    if not options.path.is_dir():
        raise PixfeatherError("error_folder_missing", path=options.path)
    output_folder = choose_output_folder(options.path, options.output)
    pictures_path = output_folder / PICTURES_FILE
    writes_pictures = options.html and not options.dry_run
    if writes_pictures and pictures_path.exists() and not options.force:
        raise PixfeatherError("error_file_exists", path=pictures_path)
    sources = find_sources(options.path, output_folder)
    if not sources:
        raise PixfeatherError("error_no_image", path=options.path)
    settings = Settings(
        formats=options.format,
        quality=options.quality,
        maximum_width=options.max_width,
        widths=options.widths,
        is_dry_run=options.dry_run,
        replaces_files=options.force,
    )
    results = convert_sources(sources, output_folder, settings, show_progress)
    print(format_report(results, settings, language))
    pictures = build_pictures(results) if writes_pictures else ""
    if pictures:
        write_file(pictures_path, pictures.encode())
    print(translate(language, "dry_run" if options.dry_run else "written", folder=output_folder))
    problems = {result.problem.message_key for result in results if result.problem}
    return CONVERSION_FAILED if problems - SKIPPED_IMAGES else SUCCESS


def show_progress(done_count: int, total: int) -> None:
    if sys.stderr.isatty():
        end = "\r" if done_count < total else "\r\033[K"
        print(f"{done_count}/{total}", end=end, file=sys.stderr, flush=True)


def prepare_output(stream: TextIOWrapper) -> None:
    encoding = stream.encoding if stream.isatty() else "utf-8"
    stream.reconfigure(encoding=encoding, errors="backslashreplace")


def main(arguments: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        prepare_output(stream)
    given = sys.argv[1:] if arguments is None else arguments
    language = select_language(given)
    options = build_parser(language).parse_args(given)
    try:
        return run(language, options)
    except PixfeatherError as error:
        print(translate(language, error.message_key, **error.values), file=sys.stderr)
    except OSError as error:
        print(translate(language, "error_system", details=error), file=sys.stderr)
    return EXECUTION_ERROR
