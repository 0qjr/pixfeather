import struct
import warnings
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

from pixfeather.errors import PixfeatherError

READ_FORMATS = ("JPEG", "PNG", "WEBP")
ANIMATED_FORMATS = {"PNG", "WEBP"}
DEFAULT_QUALITIES = {"webp": 80, "avif": 60}
MAXIMUM_SIDES = {"webp": 16383, "avif": 65535}
HIGH_DEPTH_MODES = {"I", "I;16", "I;16B", "I;16L", "I;16N"}
HIGH_DEPTH_STEP = 257
DECODING_ERRORS = (OSError, SyntaxError, ValueError, EOFError, struct.error)
SRGB_PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))

warnings.simplefilter("ignore", Image.DecompressionBombWarning)


def load_image(path: Path) -> Image.Image:
    try:
        with Image.open(path, formats=READ_FORMATS) as image:
            if image.format in ANIMATED_FORMATS and getattr(image, "is_animated", False):
                raise PixfeatherError("animated_image")
            return normalize_image(image)
    except Image.DecompressionBombError as error:
        raise PixfeatherError("image_too_large") from error
    except DECODING_ERRORS as error:
        raise PixfeatherError("image_unreadable") from error


def normalize_image(image: Image.Image) -> Image.Image:
    image.load()
    profile = image.info.get("icc_profile")
    upright = ImageOps.exif_transpose(image)
    if upright.mode in HIGH_DEPTH_MODES:
        upright = upright.point(lambda value: value / HIGH_DEPTH_STEP).convert("L")
    if upright.has_transparency_data:
        upright = upright.convert("RGBA")
    elif upright.mode not in ("L", "RGB", "CMYK"):
        upright = upright.convert("RGB")
    colored = apply_profile(upright, profile) if profile else upright
    result = colored if colored.mode in ("RGB", "RGBA") else colored.convert("RGB")
    result.info = {}
    return result


def apply_profile(image: Image.Image, profile: bytes) -> Image.Image:
    output_mode = "RGBA" if image.mode == "RGBA" else "RGB"
    try:
        return ImageCms.profileToProfile(
            image, ImageCms.ImageCmsProfile(BytesIO(profile)), SRGB_PROFILE, outputMode=output_mode
        )
    except (ImageCms.PyCMSError, OSError):
        return image


def resize_image(image: Image.Image, width: int) -> Image.Image:
    if width >= image.width:
        return image
    height = max(1, round(image.height * width / image.width))
    return image.resize((width, height), Image.Resampling.LANCZOS)


def encode_image(image: Image.Image, image_format: str, quality: int) -> bytes:
    if max(image.size) > MAXIMUM_SIDES[image_format]:
        raise PixfeatherError(
            "image_too_long", format=image_format, maximum=MAXIMUM_SIDES[image_format]
        )
    buffer = BytesIO()
    image.save(buffer, image_format.upper(), quality=quality)
    return buffer.getvalue()
