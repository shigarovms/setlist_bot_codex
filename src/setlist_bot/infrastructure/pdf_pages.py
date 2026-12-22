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
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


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
    except subprocess.CalledProcessError as exc:
        if b"incorrect password" in exc.stderr.lower():
            raise AppError("pdf_background_password") from exc
        raise AppError("pdf_background_file") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AppError("pdf_background_processing") from exc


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
    require(result.startswith(PNG_SIGNATURE), "pdf_background_file")
    return result


def image_source(source: bytes, *, formats: tuple[str, ...]) -> Image.Image:
    try:
        with Image.open(BytesIO(source), formats=formats) as original:
            require(
                original.width * original.height <= MAX_IMAGE_PIXELS, "pdf_background_dimensions"
            )
            original.thumbnail((BACKGROUND_EDGE, BACKGROUND_EDGE))
            image = ImageOps.exif_transpose(original)
            rgba = image.convert("RGBA")
            white = Image.new("RGB", rgba.size, "white")
            white.paste(rgba, mask=rgba.getchannel("A"))
            return white
    except Image.DecompressionBombError as exc:
        raise AppError("pdf_background_dimensions") from exc
    except (OSError, ValueError, SyntaxError) as exc:
        raise AppError("pdf_background_file") from exc


def check_source(source: bytes) -> bool:
    require(bool(source), "pdf_background_empty")
    require(len(source) <= MAX_BACKGROUND_BYTES, "pdf_background_size")
    pdf = source.startswith(b"%PDF-")
    require(pdf or source.startswith((PNG_SIGNATURE, b"\xff\xd8")), "pdf_background_format")
    return pdf


def background_pages(source: bytes) -> int:
    if check_source(source):
        count = pdf_page_count(source)
        require(count <= MAX_BACKGROUND_PAGES, "pdf_background_page_limit")
        return count
    image_source(source, formats=("PNG", "JPEG"))
    return 1


def background_image(source: bytes, page: int) -> bytes:
    if check_source(source):
        require(1 <= page <= background_pages(source), "pdf_background_page")
        source = pdf_page_image(source, page, BACKGROUND_EDGE)
    else:
        require(page == 1, "pdf_background_page")
    image = image_source(source, formats=("PNG", "JPEG"))
    output = BytesIO()
    image.save(output, format="PNG")
    if output.tell() > 2 * 1024 * 1024:
        output = BytesIO()
        image.save(output, format="JPEG", quality=94, subsampling=0)
    return output.getvalue()
