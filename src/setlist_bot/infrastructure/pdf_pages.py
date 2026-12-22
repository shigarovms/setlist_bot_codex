"""Bounded rasterization of uploaded backgrounds and generated PDF previews."""

import os
import re
import subprocess
from io import BytesIO

from PIL import Image, ImageOps

from setlist_bot.domain.rules import AppError, require

MAX_BACKGROUND_BYTES = 12 * 1024 * 1024
MAX_BACKGROUND_PAGES = 200
MAX_IMAGE_PIXELS = 32_000_000
BACKGROUND_EDGE = 2200
PREVIEW_EDGE = 1400


def poppler(program: str, *arguments: str, source: bytes) -> bytes:
    try:
        return subprocess.run(
            [program, *arguments],
            input=source,
            capture_output=True,
            env={"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"},
            check=True,
            timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise AppError("pdf_background_file") from exc


def pdf_page_count(source: bytes) -> int:
    result = poppler("pdfinfo", "-", source=source)
    pages = re.search(rb"^Pages:\s*([0-9]+)", result, re.MULTILINE)
    require(pages is not None, "pdf_background_file")
    assert pages is not None
    count = int(pages[1])
    require(count > 0, "pdf_background_file")
    return count


def pdf_page_image(source: bytes, page: int, edge: int = PREVIEW_EDGE) -> bytes:
    require(page > 0, "input")
    result = poppler(
        "pdftoppm",
        "-f",
        str(page),
        "-l",
        str(page),
        "-singlefile",
        "-cropbox",
        "-scale-to",
        str(edge),
        "-png",
        "-",
        source=source,
    )
    require(result.startswith(b"\x89PNG\r\n\x1a\n"), "pdf_background_file")
    return result


def image_source(source: bytes, *, formats: tuple[str, ...]) -> Image.Image:
    try:
        with Image.open(BytesIO(source), formats=formats) as original:
            require(original.width * original.height <= MAX_IMAGE_PIXELS, "pdf_background_file")
            image = ImageOps.exif_transpose(original)
            image.thumbnail((BACKGROUND_EDGE, BACKGROUND_EDGE))
            rgba = image.convert("RGBA")
            white = Image.new("RGB", rgba.size, "white")
            white.paste(rgba, mask=rgba.getchannel("A"))
            return white
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise AppError("pdf_background_file") from exc


def background_pages(source: bytes) -> int:
    require(0 < len(source) <= MAX_BACKGROUND_BYTES, "pdf_background_size")
    if source.startswith(b"%PDF-"):
        count = pdf_page_count(source)
        require(count <= MAX_BACKGROUND_PAGES, "pdf_background_file")
        return count
    image_source(source, formats=("PNG", "JPEG"))
    return 1


def background_image(source: bytes, page: int) -> bytes:
    require(0 < len(source) <= MAX_BACKGROUND_BYTES, "pdf_background_size")
    if source.startswith(b"%PDF-"):
        require(1 <= page <= background_pages(source), "input")
        source = pdf_page_image(source, page, BACKGROUND_EDGE)
    else:
        require(page == 1, "input")
    image = image_source(source, formats=("PNG", "JPEG"))
    output = BytesIO()
    image.save(output, format="PNG")
    if output.tell() > 2 * 1024 * 1024:
        output = BytesIO()
        image.save(output, format="JPEG", quality=94, subsampling=0)
    return output.getvalue()
