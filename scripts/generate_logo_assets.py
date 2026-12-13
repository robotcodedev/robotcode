"""Regenerate the RobotCode logo exports from the tracked SVG sources.

Run `python scripts/generate_logo_assets.py` with `fonttools[woff]`,
`rsvg-convert` (librsvg), and `magick` (ImageMagick 7) available.
"""

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import SVGPath
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "docs/src/assets/robotcode-logo.svg"
GLYPH_SOURCE = ROOT / "icons/robotcode-glyph.svg"
FONT = ROOT / "icons/robotcode.woff2"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
SVG = f"{{{SVG_NAMESPACE}}}"


def save_svg(element: ET.Element, path: Path) -> None:
    ET.indent(element, space="  ")
    path.write_text(ET.tostring(element, encoding="unicode") + "\n", encoding="utf-8")


def render_png(source: Path, destination: Path, size: int) -> None:
    subprocess.run(
        ["rsvg-convert", "--width", str(size), "--height", str(size), "--output", str(destination), str(source)],
        check=True,
    )


def update_status_glyph(destination: Path) -> None:
    # Keep the existing codepoint, advance width, and adjacent tool and language glyphs.
    with TTFont(FONT, recalcTimestamp=False) as font:
        name = font.getBestCmap()[0xE904]
        outlines = font["glyf"]
        pen = TTGlyphPen(None)
        # Flip the SVG y-axis and align the collar to the existing status icon baseline.
        scale = font["head"].unitsPerEm / 128
        svg_pen = TransformPen(Cu2QuPen(pen, max_err=1), (scale, 0, 0, -scale, 0, 120.5 * scale))
        SVGPath(GLYPH_SOURCE).draw(svg_pen)
        glyph = pen.glyph()
        glyph.recalcBounds(outlines)
        outlines[name] = glyph
        font["hmtx"][name] = (font["hmtx"][name][0], glyph.xMin)
        font.save(destination)


def generate_assets(output: Path) -> None:
    ET.register_namespace("", SVG_NAMESPACE)
    icon = ET.parse(MASTER).getroot()
    dome = icon.find(f"{SVG}path[@id='dome']")
    if dome is None:
        raise ValueError(f"Missing dome path in {MASTER}")
    dome.set("stroke-width", "4.6")

    favicon = output / "robotcode-logo.svg"
    save_svg(icon, favicon)
    render_png(favicon, output / "robotcode-logo-mini.png", 64)

    icon.set("width", "16")
    icon.set("height", "16")
    save_svg(icon, output / "robotcode.svg")

    icon.set("width", "512")
    icon.set("height", "512")
    ET.SubElement(
        icon,
        f"{SVG}path",
        {
            "d": "M 33 25 C 39 15 50 8 64 7 C 77 7 89 13 96 24"
            " C 99 29 94 31 91 27 C 88 23 85 25 82 23 C 79 21 78 19 75 19"
            " C 70 18 70 23 65 21 C 62 20 61 17 57 18 C 53 18 52 22 48 22"
            " C 44 22 42 23 39 27 C 36 31 31 29 33 25 Z",
            "fill": "#f0f7fa",
            "stroke": "#577786",
            "stroke-width": "1.5",
            "stroke-linejoin": "round",
        },
    )
    save_svg(icon, output / "winter-favicon.svg")

    marketplace_icon = output / "icon.png"
    render_png(MASTER, marketplace_icon, 1024)
    subprocess.run(
        [
            "magick",
            str(marketplace_icon),
            "-background",
            "white",
            "-alpha",
            "remove",
            "-alpha",
            "off",
            "-strip",
            "-quality",
            "94",
            str(output / "robotcode-logo.jpg"),
        ],
        check=True,
    )
    update_status_glyph(output / FONT.name)


def main() -> None:
    with TemporaryDirectory() as directory:
        output = Path(directory)
        generate_assets(output)
        for path in (
            "docs/public/robotcode-logo.svg",
            "docs/public/robotcode-logo-mini.png",
            "docs/public/robotcode-logo.jpg",
            "docs/public/winter-favicon.svg",
            "images/icon.png",
            "intellij-client/src/main/resources/images/robotcode.svg",
            "icons/robotcode.woff2",
        ):
            shutil.copyfile(output / Path(path).name, ROOT / path)

        shutil.copyfile(MASTER, ROOT / "intellij-client/src/main/resources/META-INF/pluginIcon.svg")


if __name__ == "__main__":
    main()
