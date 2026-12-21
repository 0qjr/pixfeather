# pixfeather

[Français](README.fr.md)

pixfeather converts a folder of JPEG, PNG and WebP images to WebP or AVIF, and shows the size saved.

![Terminal showing the size of four photos before and after conversion](docs/report.png)

## Installation

Python 3.11 or later and [pipx](https://pipx.pypa.io) are required.

```
pipx install git+https://github.com/0qjr/pixfeather
```

## Usage

### Convert a folder

```
$ pixfeather ./photos --format webp --max-width 1920 --quality 80
File           Result           Before     After  Saved
aldrin.jpg     aldrin.webp      2.6 MB  625.7 kB    76%
curiosity.jpg  curiosity.webp   3.0 MB  557.3 kB    81%
earth.jpg      earth.webp       6.5 MB  319.6 kB    95%
wave.jpg       wave.webp        2.4 MB  506.8 kB    78%
Total          webp            14.4 MB    2.0 MB    86%
```

The part saved includes the reduction to 1920 pixels. The results go to `photos-web`, next to `photos`, with the same subfolders. The originals are never changed.

These four images are in the public domain and come from Wikimedia Commons:

* [aldrin.jpg](https://commons.wikimedia.org/wiki/File:Aldrin_Apollo_11.jpg), NASA
* [curiosity.jpg](https://commons.wikimedia.org/wiki/File:Curiosity_Self-Portrait_at_%27Big_Sky%27_Drilling_Site.jpg), NASA
* [earth.jpg](https://commons.wikimedia.org/wiki/File:The_Earth_seen_from_Apollo_17.jpg), NASA
* [wave.jpg](https://commons.wikimedia.org/wiki/File:Tsunami_by_hokusai_19th_century.jpg), Hokusai

### Several widths and picture tags

```
pixfeather ./photos --widths 480,960,1920 --format webp,avif --html
```

Each image gives one file per width and format. `pictures.html` contains one tag per image:

```html
<picture>
  <source type="image/avif" srcset="aldrin-480.avif 480w, aldrin-960.avif 960w, aldrin-1920.avif 1920w" sizes="100vw">
  <source type="image/webp" srcset="aldrin-480.webp 480w, aldrin-960.webp 960w, aldrin-1920.webp 1920w" sizes="100vw">
  <img src="aldrin-1920.webp" alt="" width="1920" height="1920" loading="lazy">
</picture>
```

Fill in `alt` with a description of the image, and set `sizes` to the width it takes in your page.

### Try without writing

```
pixfeather ./photos --dry-run
```

The images are converted in memory, so the sizes are exact and it takes as long as a conversion.

## What happens to the images

* An image is never enlarged. When a requested width is larger than the image, its own width is used.
* Transparency is kept.
* The EXIF orientation is applied, then all metadata is removed, including the GPS position.
* Colors are converted to sRGB before the color profile is removed.
* `photo.jpg` and `photo.png` in the same folder give `photo-jpg.webp` and `photo-png.webp`.
* A result heavier than its original is kept and marked in the table.
* A corrupted image is reported and the others are still converted.

## Configuration

There is no configuration file. The options are:

| Option | Effect |
| --- | --- |
| `--output` | output folder, by default the folder name followed by `-web` |
| `--format` | `webp`, `avif` or `webp,avif`, by default `webp` |
| `--quality` | from 1 to 100, by default 80 for WebP and 60 for AVIF |
| `--max-width` | reduces wider images to this width |
| `--widths` | creates several widths, cannot be used with `--max-width` |
| `--html` | writes `pictures.html` in the output folder |
| `--dry-run` | writes nothing |
| `--force` | replaces files that already exist in the output folder |
| `--lang` | `en` or `fr`, by default the language of the system |

`--quality` applies to all the chosen formats. The two scales are not equivalent: on the photos above, AVIF at 80 is heavier than WebP at 80.

Exit codes: 0 when no conversion failed, 1 when at least one image failed, 2 for an error.

## Known limits

* Animated PNG and WebP images are skipped and reported. GIF and HEIC files are ignored.
* Images above about 179 million pixels are refused. WebP accepts at most 16,383 pixels per side.
* 16 bit images are reduced to 8 bits per color.
* Hidden files and folders are ignored.

## License

[MIT](LICENSE)
