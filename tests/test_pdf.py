from copy import deepcopy
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4

from setlist_bot.domain.export_settings import BACKGROUND_COLORS, MAX_SIZE, workspace_settings
from setlist_bot.domain.importing import parse_import
from setlist_bot.domain.rules import AppError
from setlist_bot.infrastructure.pdf import STAGE_SIZE, PdfDocuments
from setlist_bot.infrastructure.pdf_pages import (
    MAX_BACKGROUND_BYTES,
    PNG_SIGNATURE,
    background_image,
    background_pages,
)


def sample_payload():
    source = Path(__file__).with_name("fixtures").joinpath("repertoire.tsv").read_text()
    items = [{**row.data, "pause_before": None} for row in parse_import(source).rows]
    return {
        "group_name": "Пример коллектива",
        "concert_date": "2026-12-31",
        "concert_title": "Новогодний концерт",
        "version": 7,
        "approved": False,
        "snapshot": {
            "default_pause_seconds": 5,
            "blocks": [
                {
                    "title": "",
                    "kind": "main",
                    "break_seconds": 0,
                    "items": items,
                }
            ],
        },
    }


def reader(data):
    assert data.startswith(b"%PDF-")
    return PdfReader(BytesIO(data))


def text(pdf):
    return "\n".join(page.extract_text() for page in pdf.pages)


@pytest.mark.parametrize("format", ["PNG", "JPEG"])
def test_background_accepts_png_and_jpeg_as_a_single_page(format):
    source = BytesIO()
    Image.new("RGB", (210, 297), color=(0, 0, 0)).save(source, format=format)
    assert background_pages(source.getvalue()) == 1
    with Image.open(BytesIO(background_image(source.getvalue(), 1))) as normalized:
        assert normalized.size == (210, 297)
        assert normalized.getpixel((40, 40)) == (0, 0, 0)
    with pytest.raises(AppError, match="pdf_background_page"):
        background_image(source.getvalue(), 2)


@pytest.mark.parametrize(
    ("source", "error"),
    [
        (b"", "pdf_background_empty"),
        (b"PK\x03\x04unsupported", "pdf_background_format"),
        (PNG_SIGNATURE + b"corrupt", "pdf_background_file"),
        (b"%PDF-1.7\ntruncated", "pdf_background_file"),
    ],
)
def test_background_reports_file_specific_errors(source, error):
    with pytest.raises(AppError, match=error):
        background_pages(source)


def test_background_reports_size_and_password():
    with pytest.raises(AppError, match="pdf_background_size"):
        background_pages(b"x" * (MAX_BACKGROUND_BYTES + 1))
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("test-password")
    source = BytesIO()
    writer.write(source)
    with pytest.raises(AppError, match="pdf_background_password"):
        background_pages(source.getvalue())


def test_helvetica_bold_prints_latin_and_preserves_cyrillic_in_autoformat():
    payload = sample_payload()
    payload["snapshot"]["blocks"][0]["items"][0]["title"] = "English title"
    payload["settings"] = {"font": "helvetica", "size": 40, "align": "center", "pages": "auto"}
    documents = PdfDocuments()
    layout = documents.preview(payload, ("musicians",), "ru")
    pdf = reader(documents.render(payload, "musicians", "ru", False))
    assert len(pdf.pages) == layout["page_counts"]["musicians"]
    printed = {}
    for page in pdf.pages:
        page.extract_text(
            visitor_text=lambda value, cm, tm, font, size: printed.update(
                {value.strip(): str(font["/BaseFont"])} if value.strip() and font else {}
            )
        )
    assert printed["English title"] == "/Helvetica-Bold"
    assert "LiberationSans-Bold" in printed["Славик"]


@pytest.mark.parametrize("audience", ["musicians", "lights"])
def test_a4_cyrillic_fonts_clean_header_on_every_page_and_unchanged_payload(audience):
    payload = sample_payload()
    before = deepcopy(payload)
    pdf = reader(PdfDocuments().render(payload, audience, "ru", False))
    for page in pdf.pages:
        width, height = float(page.mediabox.width), float(page.mediabox.height)
        assert sorted((width, height)) == pytest.approx(sorted(A4), abs=0.01)
        assert (height > width) == (audience == "musicians")
        assert "ЧЕРНОВИК" not in page.extract_text()
        assert ("Страница" in page.extract_text()) == (len(pdf.pages) > 1)
        font_dict = page["/Resources"]["/Font"].get_object()
        noto = [
            f.get_object()
            for f in font_dict.values()
            if "NotoSans" in str(f.get_object().get("/BaseFont"))
        ]
        assert noto and all("/FontFile2" in f["/FontDescriptor"] for f in noto)
    normalized = " ".join(text(pdf).split())
    for row in payload["snapshot"]["blocks"][0]["items"]:
        assert row["title"] in normalized
    assert payload == before


def test_musicians_keep_large_type_and_omit_all_technical_song_fields():
    payload = sample_payload()
    pdf = reader(PdfDocuments().render(payload, "musicians", "ru", False))
    assert len(pdf.pages) >= 1
    seen_sizes = []
    for page in pdf.pages:
        page.extract_text(
            visitor_text=lambda value, cm, tm, font, size: seen_sizes.append((value, size))
        )
    assert any("Славик" in value and size == MAX_SIZE for value, size in seen_sizes)
    assert "03:43" not in text(pdf) and "BPM" not in text(pdf)
    assert "фиолетовый" not in text(pdf) and "коммент" not in text(pdf)
    assert "Чистое время" not in text(pdf)
    assert any(value.strip() == "Славик" for value, _ in seen_sizes)


@pytest.mark.parametrize("hide_header", [False, True])
def test_short_musician_list_is_centered_on_the_sheet(hide_header):
    from reportlab.pdfbase import pdfmetrics

    payload = sample_payload()
    payload["hide_header"] = hide_header
    payload["settings"] = {"font": "noto", "size": 40, "align": "left", "pages": 1}
    payload["snapshot"]["blocks"][0]["items"] = payload["snapshot"]["blocks"][0]["items"][:1]
    pdf = reader(PdfDocuments().render(payload, "musicians", "ru", False))
    assert len(pdf.pages) == 1
    positions = []

    def record(value, cm, tm, font, size):
        if value.strip() == "Розовый фламинго":
            width = pdfmetrics.stringWidth(value.strip(), "Setlist-noto-Bold", size)
            positions.append((cm[4] + tm[4] + width / 2, cm[5] + tm[5] + size * 0.4, size))

    pdf.pages[0].extract_text(visitor_text=record)
    assert len(positions) == 1
    x, y, size = positions[0]
    assert x == pytest.approx(A4[0] / 2, abs=0.1)
    assert y == pytest.approx(A4[1] / 2, abs=0.1)
    assert size == MAX_SIZE


@pytest.mark.parametrize(
    ("color", "backing", "expected_backing"),
    [(None, True, True), ("navy", True, True), ("gold", False, False), ("white", True, False)],
)
def test_musician_background_styles_apply_to_every_printed_line(color, backing, expected_backing):
    payload = sample_payload()
    payload["bot_username"] = "ExampleBot"
    image = BytesIO()
    Image.new("RGB", (210, 297), color="black").save(image, format="PNG")
    documents = PdfDocuments()
    plain_lights = documents.render(payload, "lights", "ru", False)
    plain_bytes = documents.render(payload, "musicians", "ru", False)
    plain = reader(plain_bytes)
    payload["background_image"] = image.getvalue()
    if color is not None:
        payload["background_style"] = {"color": color, "backing": backing}
    decorated = reader(documents.render(payload, "musicians", "ru", False))
    assert documents.render(payload, "lights", "ru", False) == plain_lights
    expected_ink = HexColor(BACKGROUND_COLORS[color or "black"]).rgb()
    assert len(plain.pages) == len(decorated.pages)
    assert text(plain) == text(decorated)
    for default, page in zip(plain.pages, decorated.pages, strict=True):
        assert not default.images and page.images
        operations = page.get_contents().operations
        assert not any(opcode == b"Tr" for _, opcode in operations)
        rects = [
            coordinates
            for index, (coordinates, opcode) in enumerate(operations[:-1])
            if opcode == b"re" and operations[index + 1][1] == b"f*"
        ]
        if expected_backing:
            assert len(rects) > 3
            assert all(rect[2] < float(page.mediabox.width) for rect in rects)
            assert sum(rect[1] > float(page.mediabox.height) - 30 for rect in rects) == 2
            assert sum(0 < rect[1] < 20 and rect[3] < 8 for rect in rects) == (
                len(decorated.pages) > 1
            )
        else:
            assert not rects
        active = (0, 0, 0)
        stack = []
        for args, opcode in operations:
            if opcode == b"q":
                stack.append(active)
            elif opcode == b"Q":
                active = stack.pop()
            elif opcode == b"rg":
                active = tuple(float(part) for part in args)
            elif opcode in (b"Tj", b"TJ"):
                assert active == pytest.approx(expected_ink, abs=1e-6)
    if color is not None:
        del payload["background_image"]
        assert documents.render(payload, "musicians", "ru", False) == plain_bytes


def test_preview_matches_both_pdf_layouts_without_drawing_or_writing_pages(monkeypatch):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import Paragraph

    payload = sample_payload()
    payload["snapshot"]["blocks"][0]["items"] *= 5
    payload["lighting_snapshot"] = payload["snapshot"]
    payload["settings"] = {"font": "serif", "size": 40, "align": "center", "pages": 1}
    documents = PdfDocuments()

    def fail(*args, **kwargs):
        pytest.fail("Page preview must not draw or write PDF pages")

    with monkeypatch.context() as patch:
        patch.setattr(Canvas, "save", fail)
        patch.setattr(Canvas, "showPage", fail)
        patch.setattr(Paragraph, "drawOn", fail)
        fitted = documents.preview(payload, ("musicians", "lights"), "ru")
    assert fitted["font_size"] == 12
    assert fitted["legibility"] == "very_small"
    assert fitted["recommended_pages"] > fitted["page_counts"]["musicians"] > 1
    for audience in ("musicians", "lights"):
        pdf = reader(documents.render(payload, audience, "ru", False))
        assert fitted["page_counts"][audience] == len(pdf.pages)


def test_fit_chooses_the_largest_size_that_matches_target_and_manual_preview_agrees():
    payload = sample_payload()
    payload["settings"] = {"font": "open", "size": 40, "align": "left"}
    documents = PdfDocuments()
    block = payload["snapshot"]["blocks"][0]
    block["items"] = (block["items"] * 4)[:40]
    fixed = documents.preview(payload, ("musicians",), "en")
    payload["settings"]["pages"] = 2
    fitted = documents.preview(payload, ("musicians",), "en")
    assert fixed["page_counts"]["musicians"] > 2 == fitted["page_counts"]["musicians"]
    assert fitted["legibility"] == "small" and fitted["recommended_pages"] == 3
    pdf = reader(documents.render(payload, "musicians", "en", True))
    assert len(pdf.pages) == 2
    sizes = []
    for page in pdf.pages:
        page.extract_text(visitor_text=lambda value, _cm, _tm, _font, size: sizes.append(size))
    assert max(sizes) == fitted["font_size"] < 40
    payload["settings"] = {"font": "open", "size": fitted["font_size"] + 1, "align": "left"}
    assert documents.preview(payload, ("musicians",), "en")["page_counts"]["musicians"] > 2


def test_automatic_page_count_keeps_stage_size_and_matches_the_export():
    payload = sample_payload()
    payload["snapshot"]["blocks"][0]["items"] *= 5
    documents = PdfDocuments()
    manual = {"font": "open", "size": STAGE_SIZE, "align": "left"}
    payload["settings"] = workspace_settings(manual)
    assert payload["settings"] == manual
    stage = documents.preview(payload, ("musicians",), "en")
    payload["settings"] = {**workspace_settings({}), **manual}
    auto = documents.preview(payload, ("musicians",), "en")
    assert auto["font_size"] >= STAGE_SIZE and "legibility" not in auto
    assert auto["target_pages"] == stage["page_counts"]["musicians"] > 1
    pdf = reader(documents.render(payload, "musicians", "en", True))
    assert len(pdf.pages) == auto["page_counts"]["musicians"] == auto["target_pages"]


def test_lights_include_fields_timing_blocks_encore_and_positive_lead_ins():
    payload = sample_payload()
    first = payload["snapshot"]["blocks"][0]
    first["break_seconds"] = 900
    first["items"][1]["pause_before"] = 30
    first["items"][0]["lights"] = "<laser> & белый"
    first["items"][0]["comment"] = "KEY: Bbmin; <выход> & актёр"
    payload["snapshot"]["blocks"].append(
        {
            "title": "Бис",
            "kind": "encore",
            "break_seconds": 0,
            "items": [deepcopy(first["items"][0])],
        }
    )
    pdf = reader(PdfDocuments().render(payload, "lights", "ru", False))
    value = " ".join(text(pdf).split())
    for expected in (
        "03:43",
        "103",
        "<laser> & белый",
        "KEY: Bbmin;",
        "<выход> & актёр",
        "15:00",
        "00:30",
    ):
        assert expected in value
    assert "Подводка: 00:05" not in value and "Подводка: 00:00" not in value
    for page in pdf.pages:
        if "Розовый" in page.extract_text() or "Комета" in page.extract_text():
            assert "BPM" in page.extract_text() and "Комментарий" in page.extract_text()


def test_approved_english_export_and_optional_transliteration_do_not_change_latin_titles():
    payload = sample_payload()
    payload["approved"] = True
    original = deepcopy(payload)
    pdf = reader(PdfDocuments().render(payload, "musicians", "en", True))
    value = " ".join(text(pdf).split())
    assert "Slavik" in value and "VIBY" in value and "Славик" not in value
    assert "DRAFT" not in value and "APPROVED" not in value
    assert payload == original


@pytest.mark.parametrize("audience", ["musicians", "lights"])
@pytest.mark.parametrize("language", ["ru", "en"])
def test_pdf_omits_approval_status_and_person_but_keeps_bot_credit(audience, language):
    payload = sample_payload()
    payload["approved"] = True
    payload["bot_username"] = "botToPract696_bot"
    payload["snapshot"]["approved_by"] = "Илья UniqueApprover"
    value = text(reader(PdfDocuments().render(payload, audience, language, False)))
    for forbidden in ("Илья", "UniqueApprover", "Одобрен", "Утвержд", "APPROVED", "Approved by"):
        assert forbidden not in value
    assert "@botToPract696_bot" in value and payload["group_name"] in value


@pytest.mark.parametrize("audience", ["musicians", "lights"])
@pytest.mark.parametrize("multiple", [False, True])
def test_header_can_be_hidden_and_pages_are_numbered_only_when_needed(audience, multiple):
    payload = sample_payload()
    payload["hide_header"] = True
    payload["bot_username"] = "ExampleBot"
    block = payload["snapshot"]["blocks"][0]
    block["items"] *= 5 if multiple else 1
    if not multiple:
        block["items"] = block["items"][:1]
    payload["lighting_snapshot"] = payload["snapshot"]
    documents = PdfDocuments()
    count = documents.preview(payload, (audience,), "ru")["page_counts"][audience]
    pdf = reader(documents.render(payload, audience, "ru", False))
    assert len(pdf.pages) == count
    assert (len(pdf.pages) > 1) == multiple
    for index, page in enumerate(pdf.pages, start=1):
        value = page.extract_text()
        assert payload["group_name"] not in value and "@ExampleBot" not in value
        assert (f"Страница {index}" in value) == multiple


@pytest.mark.parametrize("audience", ["musicians", "lights"])
@pytest.mark.parametrize("language", ["ru", "en"])
def test_header_aligns_capitals_and_reserves_space_for_bot_credit(audience, language):
    from reportlab.pdfbase import pdfmetrics

    from setlist_bot.infrastructure.pdf import FONT

    payload = sample_payload()
    payload["concert_title"] = "Большой концерт " * 20
    payload["bot_username"] = "setListDuration_bot"
    pdf = reader(PdfDocuments().render(payload, audience, language, language == "en"))
    for page in pdf.pages:
        header = {}

        def capture(value, cm, tm, font, size, header=header):
            if value.startswith(payload["group_name"]) or "@setListDuration_bot" in value:
                cap = font["/FontDescriptor"]["/CapHeight"]
                header[size] = (value.strip(), tm[4], tm[5] + size * cap / 1000)

        page.extract_text(visitor_text=capture)
        info, left, info_top = header[10]
        _, right, credit_top = header[7]
        assert info_top == pytest.approx(credit_top, abs=0.01)
        assert info.endswith("…")
        assert left + pdfmetrics.stringWidth(info, FONT, 10) + 11.99 <= right


def test_long_titles_and_large_setlists_add_pages_without_shrinking_or_losing_titles():
    payload = sample_payload()
    block = payload["snapshot"]["blocks"][0]
    template = deepcopy(block["items"][0])
    block["items"] = [{**template, "title": f"Песня {n:03d}"} for n in range(1, 101)]
    block["items"][50]["title"] = "Длинная " + "Ш" * 190
    pdf = reader(PdfDocuments().render(payload, "musicians", "ru", False))
    value = "".join(text(pdf).split())
    assert 8 <= len(pdf.pages) <= 10
    for n in range(1, 101):
        if n != 51:
            assert f"Песня{n:03d}" in value
    assert value.count("Ш") == 190
    sizes = []
    for page in pdf.pages:
        page.extract_text(
            visitor_text=lambda value, cm, tm, font, size: sizes.append((value, size))
        )
    assert all(size == MAX_SIZE for value, size in sizes if "Песня" in value or "Ш" in value)


def test_large_lighting_notes_split_across_pages_and_repeat_headers():
    payload = sample_payload()
    payload["snapshot"]["blocks"][0]["items"][0]["comment"] = (
        "Начало " + "оченьдлинныйтекст " * 110 + "КОНЕЦ"
    )
    pdf = reader(PdfDocuments().render(payload, "lights", "ru", False))
    value = text(pdf)
    assert len(pdf.pages) > 2 and "Начало" in value and "КОНЕЦ" in value
    assert sum("Комментарий" in page.extract_text() for page in pdf.pages) >= 2


@pytest.mark.parametrize(
    ("language", "label"),
    [
        ("ru", "Запланированная длительность выступления"),
        ("en", "Planned performance duration"),
    ],
)
def test_lighting_pdf_uses_planned_duration_without_replacing_song_or_pause_times(language, label):
    from setlist_bot.domain.rules import pause_item, totals

    payload = sample_payload()
    items = payload["snapshot"]["blocks"][0]["items"]
    payload["snapshot"]["blocks"][0]["items"] = [items[0], pause_item(180, ""), items[1]]
    payload["performance_duration_seconds"] = 45 * 60
    before = deepcopy(payload)
    musician_text = text(reader(PdfDocuments().render(payload, "musicians", language, False)))
    lighting_text = text(reader(PdfDocuments().render(payload, "lights", language, False)))
    assert "03:00" not in musician_text
    assert "03:00" in lighting_text
    assert totals(payload["snapshot"])[2] == 223 + 180 + 218
    assert "10:21" not in lighting_text
    assert f"{label}: 45:00" in lighting_text
    assert payload == before
    del payload["performance_duration_seconds"]
    lighting_text = text(reader(PdfDocuments().render(payload, "lights", language, False)))
    assert label not in lighting_text and "10:21" not in lighting_text


@pytest.mark.parametrize("font_size", [12, 22, 30, 42])
def test_musician_baseline_spacing_scales_with_type_and_manual_warnings(font_size):
    payload = sample_payload()
    block = payload["snapshot"]["blocks"][0]
    block["items"] = [{**block["items"][0], "title": "Комета"}] * 5
    payload["settings"] = {"font": "noto", "size": font_size, "align": "left"}
    documents = PdfDocuments()
    preview = documents.preview(payload, ("musicians",), "ru")
    assert preview["font_size"] == font_size
    assert ("legibility" in preview) == (font_size < STAGE_SIZE)
    pdf = reader(documents.render(payload, "musicians", "ru", False))
    baselines = []

    def record(value, cm, tm, font, size):
        if "Комета" in value:
            baselines.append(cm[5] + tm[5])

    pdf.pages[0].extract_text(visitor_text=record)
    assert len(baselines) == 5
    for first, second in zip(baselines, baselines[1:], strict=False):
        assert 1.15 * font_size <= first - second <= 1.4 * font_size


@pytest.mark.parametrize(("count", "target", "expected"), [(8, 2, [4, 4]), (3, 5, [1, 1, 1])])
def test_explicit_sheets_balance_short_lists_without_empty_pages(count, target, expected):
    payload = sample_payload()
    block = payload["snapshot"]["blocks"][0]
    block["items"] = [{**block["items"][0], "title": "Комета"}] * count
    payload["settings"] = {"font": "noto", "size": 40, "align": "left", "pages": target}
    documents = PdfDocuments()
    preview = documents.preview(payload, ("musicians",), "ru")
    pdf = reader(documents.render(payload, "musicians", "ru", False))
    assert preview["page_counts"]["musicians"] == len(pdf.pages) == len(expected)
    assert [page.extract_text().count("Комета") for page in pdf.pages] == expected
