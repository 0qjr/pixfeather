import re
from collections.abc import Callable, Iterator
from functools import partial

from pixfeather.batch import Output, Result, Settings
from pixfeather.translation import translate

Translator = Callable[..., str]
Row = tuple[str, str, str, str, str, str]
UNITS = ("unit_bytes", "unit_kilobytes", "unit_megabytes", "unit_gigabytes")
UNIT_STEP = 1000
HIDDEN_CHARACTERS = re.compile(r"[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def format_report(results: list[Result], settings: Settings, language: str) -> str:
    text = partial(translate, language)
    header = tuple(text(f"column_{name}") for name in ("file", "result", "before", "after", "gain"))
    rows = [row for result in results for row in build_rows(result, text)]
    totals = list(build_totals(results, settings, text))
    return align_rows([(*header, ""), *rows, *totals])


def build_rows(result: Result, text: Translator) -> Iterator[Row]:
    name = clean_name(str(result.source.relative_path))
    if result.problem:
        problem = text(result.problem.message_key, **result.problem.values)
        yield name, "", "", "", "", problem
        return
    for output in result.outputs:
        note = ""
        if output.already_existed:
            note = text("already_exists")
        elif output.size > result.original_size:
            note = text("heavier")
        yield (
            name,
            clean_name(str(output.relative_path)),
            format_size(result.original_size, text),
            format_size(output.size, text),
            format_gain(result.original_size, output.size, text),
            note,
        )


def build_totals(results: list[Result], settings: Settings, text: Translator) -> Iterator[Row]:
    widths = settings.widths or (None,)
    for image_format in settings.formats:
        for width in widths:
            pairs = [
                (result.original_size, output.size)
                for result in results
                if (output := find_output(result, image_format, width))
                and not output.already_existed
            ]
            if pairs:
                before, after = (sum(sizes) for sizes in zip(*pairs, strict=True))
                yield (
                    text("total"),
                    f"{image_format} {width or ''}".strip(),
                    format_size(before, text),
                    format_size(after, text),
                    format_gain(before, after, text),
                    "",
                )


def find_output(result: Result, image_format: str, width: int | None) -> Output | None:
    if result.problem:
        return None
    return next(
        (
            output
            for output in result.outputs
            if output.format == image_format
            and (width is None or output.width == min(width, result.original_width))
        ),
        None,
    )


def clean_name(name: str) -> str:
    return HIDDEN_CHARACTERS.sub("?", name)


def format_size(size: int, text: Translator) -> str:
    value = float(size)
    unit = 0
    while round(value, 1) >= UNIT_STEP and unit < len(UNITS) - 1:
        value /= UNIT_STEP
        unit += 1
    number = f"{value:.0f}" if unit == 0 else f"{value:.1f}".replace(".", text("decimal_mark"))
    return f"{number} {text(UNITS[unit])}"


def format_gain(before: int, after: int, text: Translator) -> str:
    return text("percentage", value=round(100 * (before - after) / before))


def align_rows(rows: list[Row]) -> str:
    widths = [max(map(len, column)) for column in zip(*rows, strict=True)]
    lines = []
    for file, result, *numbers, note in rows:
        cells = [file.ljust(widths[0]), result.ljust(widths[1])]
        cells.extend(
            number.rjust(width) for number, width in zip(numbers, widths[2:5], strict=True)
        )
        lines.append("  ".join([*cells, note]).rstrip())
    return "\n".join(lines)
