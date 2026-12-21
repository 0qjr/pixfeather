from io import BytesIO

import pytest
from PIL import Image, ImageCms

from pixfeather.convert import encode_image, load_image, resize_image
from pixfeather.errors import PixfeatherError

ORIENTATION = 0x0112
GPS = 0x8825
RED = (220, 30, 30)
BLUE = (30, 30, 220)


def convert(image: Image.Image, image_format: str) -> Image.Image:
    return Image.open(BytesIO(encode_image(image, image_format, 90)))


def is_close(first: tuple[int, ...], second: tuple[int, ...], tolerance: int = 12) -> bool:
    return all(abs(one - other) <= tolerance for one, other in zip(first, second, strict=True))


@pytest.mark.parametrize("image_format", ["webp", "avif"])
@pytest.mark.parametrize("mode", ["RGBA", "LA", "P", "RGB"])
def test_transparency_is_kept(save_image, image_format, mode):
    image = Image.new("RGBA", (40, 20), (0, 0, 0, 0))
    image.paste((255, 255, 255, 255), (20, 0, 40, 20))
    options = {}
    if mode == "RGB":
        image = image.convert("RGB")
        options = {"transparency": (0, 0, 0)}
    path = save_image("logo.png", image.convert(mode), **options)

    result = convert(load_image(path), image_format).convert("RGBA")

    assert result.getpixel((5, 10))[3] == 0
    assert result.getpixel((35, 10))[3] == 255


@pytest.mark.parametrize("image_format", ["webp", "avif"])
def test_orientation_is_applied_and_metadata_removed(save_image, image_format):
    image = Image.new("RGB", (60, 30), RED)
    image.paste(BLUE, (30, 0, 60, 30))
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    exif.get_ifd(GPS)[1] = "N"
    path = save_image("photo.jpg", image, exif=exif, comment=b"private", quality=95)
    assert Image.open(path).getexif().get_ifd(GPS)

    result = convert(load_image(path), image_format)

    assert result.size == (30, 60)
    assert is_close(result.convert("RGB").getpixel((15, 10)), RED)
    assert is_close(result.convert("RGB").getpixel((15, 50)), BLUE)
    assert not result.getexif()
    assert not {"exif", "xmp", "icc_profile", "comment"} & result.info.keys()


def build_swapped_profile() -> bytes:
    content = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    swaps = ((b"rXYZ", b"temp"), (b"bXYZ", b"rXYZ"), (b"temp", b"bXYZ"))
    for old, new in swaps:
        content = content.replace(old, new, 1)
    return content


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "P"])
def test_color_profile_is_applied(save_image, mode):
    image = Image.new("RGB", (10, 10), (255, 0, 0)).convert(mode)
    path = save_image("photo.png", image, icc_profile=build_swapped_profile())

    loaded = load_image(path)

    assert is_close(loaded.convert("RGB").getpixel((5, 5)), (0, 0, 255), tolerance=3)
    assert loaded.info == {}


def test_unusable_color_profile_is_ignored(save_image):
    lab_profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()

    for profile in (lab_profile, b"broken"):
        path = save_image("photo.png", Image.new("RGB", (10, 10), RED), icc_profile=profile)
        assert load_image(path).getpixel((5, 5)) == RED


def test_sixteen_bit_gray_keeps_its_brightness(save_image):
    path = save_image("scan.png", Image.new("I;16", (10, 10), 32768))

    assert is_close(load_image(path).getpixel((5, 5)), (128, 128, 128), tolerance=1)


def test_cmyk_photo_is_read(save_image):
    path = save_image("print.jpg", Image.new("CMYK", (10, 10), (0, 0, 0, 0)))

    assert is_close(load_image(path).getpixel((5, 5)), (255, 255, 255))


def test_images_are_never_enlarged():
    image = Image.new("RGB", (100, 50))

    assert resize_image(image, 400).size == (100, 50)
    assert resize_image(image, 40).size == (40, 20)
    assert resize_image(Image.new("RGB", (1000, 1)), 10).size == (10, 1)


def test_animated_images_are_refused(save_image):
    frames = [Image.new("RGB", (10, 10), color) for color in (RED, BLUE)]
    path = save_image("moving.webp", frames[0], save_all=True, append_images=frames[1:])

    with pytest.raises(PixfeatherError, match="animated_image"):
        load_image(path)


def test_image_beyond_the_format_limit_is_explained():
    with pytest.raises(PixfeatherError, match="image_too_long"):
        encode_image(Image.new("RGB", (16384, 1)), "webp", 80)


@pytest.mark.parametrize("kept_share", [0, 0.01, 0.5])
@pytest.mark.parametrize("extension", ["jpg", "png", "webp"])
def test_truncated_images_are_refused(save_image, kept_share, extension):
    path = save_image(f"broken.{extension}")
    content = path.read_bytes()
    path.write_bytes(content[: int(len(content) * kept_share)])

    with pytest.raises(PixfeatherError, match="image_unreadable"):
        load_image(path)


def test_too_many_pixels_are_refused(save_image, monkeypatch):
    path = save_image("photo.png")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(PixfeatherError, match="image_too_large"):
        load_image(path)
