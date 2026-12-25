import re
from contextvars import ContextVar
from datetime import date
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any, Literal, cast

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    LongTable,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    TableStyle,
)
from unidecode import unidecode

from setlist_bot.application.exports import Audience
from setlist_bot.domain.concerts import date_label
from setlist_bot.domain.display import english_colors, entry_labels, pause_title
from setlist_bot.domain.export_settings import (
    BACKGROUND_COLORS,
    MAX_SIZE,
    MIN_SIZE,
    background_style,
    settings,
)
from setlist_bot.domain.rules import clock, flat_content, is_pause
from setlist_bot.transport.i18n import tr

FONT = "SetlistNoto"
BOLD = "SetlistNotoBold"
TYPEFACES = {
    "noto": "NotoSans",
    "open": "OpenSans",
    "dejavu": "DejaVuSans",
    "liberation": "LiberationSans",
    "serif": "NotoSerif",
}
PDF_STYLE: ContextVar[dict[str, Any] | None] = ContextVar("pdf_style", default=None)
ROW_GAP = 0.10
STAGE_SIZE = 30
VERY_SMALL_SIZE = 24


class LayoutCanvas(Canvas):
    """Advance the layout canvas without creating PDF pages or serializing a document."""

    def showPage(self) -> None:
        self._startPage()  # type: ignore[attr-defined]  # ReportLab's normal canvas reset.

    def save(self) -> None:
        pass


class BackgroundCanvas(Canvas):
    def backing(self, x: float, baseline: float, width: float, size: float) -> None:
        padding = max(1.0, size * 0.07)
        self.saveState()
        self.setFillColor(colors.white)
        self.rect(
            x - padding,
            baseline - size * 0.26,
            width + 2 * padding,
            size * 1.15,
            fill=1,
            stroke=0,
        )
        self.restoreState()


class PrintParagraph(Paragraph):
    blPara: Any

    def draw(self) -> None:
        if isinstance(self.canv, BackgroundCanvas):
            # ReportLab has already wrapped the text and measured the unused width of each line.
            size = self.style.fontSize
            for index, line in enumerate(self.blPara.lines):
                unused = line[0] if self.blPara.kind == 0 else line.extraSpace
                width = self.width - unused
                if width > 0:
                    x = unused / 2 if self.style.alignment == 1 else 0
                    baseline = self.height - size - index * self.style.leading
                    self.canv.backing(x, baseline, width, size)
        super().draw()


class LayoutFrame(Frame):
    """Keep ReportLab's frame fitting rules and skip drawing each accepted flowable."""

    def add(self, flowable: Flowable, canv: Canvas, trySplit: int = 0) -> Literal[0, 1]:
        attributes = vars(flowable)
        original = attributes.get("drawOn")
        attributes["drawOn"] = lambda *_args, **_kwargs: None
        try:
            return super().add(flowable, canv, trySplit)
        finally:
            if original is None:
                del attributes["drawOn"]
            else:
                attributes["drawOn"] = original


def style() -> dict[str, Any]:
    return PDF_STYLE.get() or settings({})


@lru_cache(maxsize=1)
def register_fonts() -> None:
    fonts = Path(__file__).parents[1] / "assets" / "fonts"
    pdfmetrics.registerFont(TTFont(FONT, str(fonts / "NotoSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(fonts / "NotoSans-Bold.ttf")))
    for key, stem in TYPEFACES.items():
        for weight in ("Regular", "Bold"):
            pdfmetrics.registerFont(
                TTFont(f"Setlist-{key}-{weight}", str(fonts / f"{stem}-{weight}.ttf"))
            )


def title_text(title: str, transliterate: bool) -> str:
    if transliterate:
        return re.sub(r"[А-Яа-яЁё]+", lambda match: unidecode(match.group()), title)
    return title


def paragraph(
    text: str, size: int = 14, *, bold: bool = False, ink: colors.Color = colors.black
) -> Paragraph:
    clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    typeface = style()["font"]
    font = f"Setlist-{typeface}-{'Bold' if bold else 'Regular'}"
    if typeface == "helvetica":
        try:
            clean.encode("cp1252")
        except UnicodeEncodeError:
            # The standard PDF Helvetica font does not include Cyrillic.
            font = "Setlist-liberation-Bold"
        else:
            font = "Helvetica-Bold"
    return PrintParagraph(
        escape(clean).replace("\n", "<br/>"),
        ParagraphStyle(
            "text",
            fontName=font,
            alignment=1 if style()["align"] == "center" else 0,
            fontSize=size,
            textColor=ink,
            leading=size * 1.2,
            spaceAfter=0,
            allowWidows=1,
            allowOrphans=1,
        ),
    )


class PdfDocuments:
    """Offline A4 layouts with embedded Cyrillic fonts and stable print sizes."""

    def __init__(self) -> None:
        register_fonts()

    def render(
        self, payload: dict[str, Any], audience: Audience, language: str, transliterate: bool
    ) -> bytes:
        config = self._config(payload, audience)
        if "pages" in config:
            fit = self._fit(payload, language, transliterate, config)
            count = fit["pages"]
            config.update(size=fit["font_size"], sheets=count)
        else:
            count = self._layout(payload, audience, language, transliterate, config)
        buffer = BytesIO()
        self._layout(
            payload, audience, language, transliterate, config, output=buffer, page_count=count
        )
        return buffer.getvalue()

    @staticmethod
    def _config(payload: dict[str, Any], audience: Audience) -> dict[str, Any]:
        if audience == "lights":
            return {"font": "noto", "size": 16, "align": "left"}
        return {**settings(payload.get("settings", {})), "align": "center"}

    def preview(
        self, payload: dict[str, Any], audiences: tuple[Audience, ...], language: str
    ) -> dict[str, Any]:
        result: dict[str, Any] = {"page_counts": {}}
        for audience in audiences:
            config = self._config(payload, audience)
            source = (
                {**payload, "snapshot": payload["lighting_snapshot"]}
                if audience == "lights"
                else payload
            )
            if "pages" in config:
                fit = self._fit(source, language, language == "en", config)
                result.update({key: value for key, value in fit.items() if key != "pages"})
                count = fit["pages"]
            else:
                count = self._layout(source, audience, language, language == "en", config)
                if audience == "musicians":
                    result["font_size"] = config["size"]
                    if config["size"] < STAGE_SIZE:
                        result["recommended_pages"] = self._layout(
                            source,
                            audience,
                            language,
                            language == "en",
                            {**config, "size": STAGE_SIZE},
                        )
            result["page_counts"][audience] = count
        if result.get("font_size", STAGE_SIZE) < STAGE_SIZE:
            result["recommended_size"] = STAGE_SIZE
            result["legibility"] = (
                "very_small" if result["font_size"] < VERY_SMALL_SIZE else "small"
            )
        return result

    def _fit(
        self, payload: dict[str, Any], language: str, transliterate: bool, config: dict[str, Any]
    ) -> dict[str, Any]:
        counts: dict[int, int] = {}

        def pages(size: int) -> int:
            if size not in counts:
                counts[size] = self._layout(
                    payload, "musicians", language, transliterate, {**config, "size": size}
                )
            return counts[size]

        low, high, best = MIN_SIZE, MAX_SIZE, MIN_SIZE
        target = pages(STAGE_SIZE) if config["pages"] == "auto" else config["pages"]
        while low <= high:
            middle = (low + high) // 2
            if pages(middle) <= target:
                best, low = middle, middle + 1
            else:
                high = middle - 1
        count = pages(best)
        if config["pages"] != "auto" and count < target:
            # A short list may fit on fewer pages even at the largest type size.
            count = self._layout(
                payload,
                "musicians",
                language,
                transliterate,
                {**config, "size": best, "sheets": target},
            )
        result: dict[str, Any] = {"font_size": best, "pages": count, "target_pages": target}
        if best < STAGE_SIZE:
            result["recommended_pages"] = pages(STAGE_SIZE)
        return result

    def _layout(
        self,
        payload: dict[str, Any],
        audience: Audience,
        language: str,
        transliterate: bool,
        config: dict[str, Any],
        *,
        output: BytesIO | None = None,
        page_count: int = 1,
    ) -> int:
        # RU: Экспорт работает в потоках. ContextVar не даёт настройкам одного PDF попасть в другой.
        # EN: Thread-local rendering context prevents concurrent exports leaking font settings.
        token = PDF_STYLE.set(config)
        try:
            return self._build(payload, audience, language, transliterate, output, page_count)
        finally:
            PDF_STYLE.reset(token)

    def _build(
        self,
        payload: dict[str, Any],
        audience: Audience,
        language: str,
        transliterate: bool,
        output: BytesIO | None,
        page_count: int,
    ) -> int:
        page_size = A4 if audience == "musicians" else landscape(A4)
        show_header = not payload.get("hide_header")
        document = BaseDocTemplate(
            output if output is not None else BytesIO(),
            pagesize=page_size,
            leftMargin=28,
            rightMargin=28,
            topMargin=65 if show_header else 36,
            bottomMargin=36,
            pageCompression=1,
            invariant=1,
            title=(
                payload["group_name"]
                + " — "
                + date_label(date.fromisoformat(payload["concert_date"]), language)
                + f" — v{payload['version']}"
                if output is not None
                else ""
            ),
            author="",
        )
        snapshot = flat_content(payload["snapshot"])
        frame_class = Frame if output is not None else LayoutFrame
        padding = 6
        frame = frame_class(
            document.leftMargin,
            document.bottomMargin,
            document.width,
            document.height,
            leftPadding=padding,
            rightPadding=padding,
            topPadding=padding,
            bottomPadding=padding,
        )
        image = (
            ImageReader(BytesIO(payload["background_image"]))
            if audience == "musicians" and output is not None and payload.get("background_image")
            else None
        )
        print_style = background_style(payload.get("background_style")) if image else None
        ink = (
            colors.HexColor(BACKGROUND_COLORS[print_style["color"]])
            if print_style
            else colors.black
        )
        has_backing = bool(
            print_style and print_style["backing"] and print_style["color"] != "white"
        )
        story = (
            self._musicians(
                snapshot,
                language,
                transliterate,
                document.width - 2 * padding,
                document.height - 2 * padding,
                ink,
                center_inset=document.topMargin - document.bottomMargin
                if output is not None and page_count == 1
                else None,
            )
            if audience == "musicians"
            else self._lights(
                snapshot,
                language,
                transliterate,
                document.width,
                payload.get("performance_duration_seconds"),
            )
        )

        def decorate(canvas: Canvas, doc: BaseDocTemplate) -> None:
            width, height = page_size
            canvas.saveState()
            if image is not None:
                canvas.drawImage(image, 0, 0, width, height, preserveAspectRatio=True)
                canvas.setFillColor(ink)
            if show_header:
                self._draw_header(canvas, doc, payload, language)
            if page_count > 1:
                number = tr(language, "pdf_page", number=canvas.getPageNumber())
                right = width - doc.rightMargin
                if isinstance(canvas, BackgroundCanvas):
                    number_width = pdfmetrics.stringWidth(number, FONT, 6)
                    canvas.backing(right - number_width, 18, number_width, 6)
                canvas.setFont(FONT, 6)
                canvas.drawRightString(right, 18, number)
            canvas.restoreState()

        template = PageTemplate(id="setlist", frames=[frame], pagesize=page_size)
        if output is not None:
            template.onPage = decorate
        document.addPageTemplates(template)
        canvas_type = (
            LayoutCanvas if output is None else BackgroundCanvas if has_backing else Canvas
        )
        document.build(story, canvasmaker=canvas_type)
        return int(document.page)

    def _draw_header(
        self, canvas: Canvas, document: BaseDocTemplate, payload: dict[str, Any], language: str
    ) -> None:
        width, height = document.pagesize
        info = " · ".join(
            part
            for part in (
                payload["group_name"],
                date_label(date.fromisoformat(payload["concert_date"]), language),
                payload["concert_title"],
                payload.get("city", ""),
            )
            if part
        )
        username = str(payload.get("bot_username", "")).lstrip("@")
        credit = tr(
            language, "pdf_created_with", bot="@" + username if username else "Telegram bot"
        )
        info_size, credit_size = 10, 7
        credit_width = pdfmetrics.stringWidth(credit, FONT, credit_size)
        info_width = document.width - credit_width - 12
        baseline = height - 26
        # Align the tops of the capitals despite the two different font sizes.
        cap_height = cast(TTFont, pdfmetrics.getFont(FONT)).face.capHeight / 1000
        credit_baseline = baseline + (info_size - credit_size) * cap_height
        left = self._shorten(info, info_width, FONT, info_size)
        right = width - document.rightMargin
        if isinstance(canvas, BackgroundCanvas):
            canvas.backing(
                document.leftMargin,
                baseline,
                pdfmetrics.stringWidth(left, FONT, info_size),
                info_size,
            )
            canvas.backing(right - credit_width, credit_baseline, credit_width, credit_size)
        canvas.setFont(FONT, info_size)
        canvas.drawString(document.leftMargin, baseline, left)
        canvas.setFont(FONT, credit_size)
        canvas.drawRightString(right, credit_baseline, credit)

    @staticmethod
    def _shorten(text: str, width: float, font: str, size: int) -> str:
        text = " ".join(text.split())
        if pdfmetrics.stringWidth(text, font, size) <= width:
            return text
        while text and pdfmetrics.stringWidth(text + "…", font, size) > width:
            text = text[:-1]
        return text + "…"

    def _musicians(
        self,
        snapshot: dict[str, Any],
        language: str,
        transliterate: bool,
        width: float,
        height: float,
        ink: colors.Color,
        *,
        center_inset: float | None,
    ) -> list[Flowable]:
        rows: list[Flowable] = []
        size = style()["size"]
        gap = size * ROW_GAP
        items = snapshot["blocks"][0]["items"]
        for item in items:
            title = " ".join(title_text(item["title"], transliterate).split())
            if is_pause(item) and item.get("pause_label") == "":
                # RU: Пустая подпись означает пустую строку, но время остаётся в итоге.
                # EN: A deliberately blank stage cue occupies a row without printed time.
                rows.append(Spacer(1, size * 1.2))
                continue
            if is_pause(item):
                title = (
                    title_text(
                        pause_title(language, transliterate, label=item.get("pause_label")),
                        transliterate,
                    )
                    + "  "
                    + clock(item["duration_seconds"])
                )
            rows.append(paragraph(title, size, bold=True, ink=ink))

        breaks: set[int] = set()
        sheets = min(len(rows), style().get("sheets", 1))
        story: list[Flowable] = []
        if sheets > 1:
            heights = [row.wrap(width, height)[1] + gap for row in rows]
            if max(heights) <= height:
                breaks = self._balanced_breaks(heights, sheets, height)
        elif center_inset is not None and rows:
            # Compensate for the space reserved for the header when centering on the sheet.
            used = sum(row.wrap(width, height)[1] for row in rows) + gap * (len(rows) - 1)
            offset = (height - used - center_inset) / 2
            if offset > 0 and used + gap + offset <= height:
                story.append(Spacer(1, offset))
        for index, row in enumerate(rows):
            if index in breaks:
                story.append(PageBreak())
            story.append(KeepTogether([row, Spacer(1, gap)]))
        return story

    @staticmethod
    def _balanced_breaks(heights: list[float], sheets: int, available: float) -> set[int]:
        """Balance whole titles across the requested sheets in their original order."""

        def split(limit: float) -> set[int]:
            breaks: set[int] = set()
            used = 0.0
            for index, height in enumerate(heights):
                remaining = sheets - len(breaks) - 1
                if used and (used + height > limit or len(heights) - index == remaining):
                    breaks.add(index)
                    used = 0
                used += height
            return breaks

        # The layout uses integer font sizes and spacing in tenths of a point.
        low, high = round(max(heights) * 10), int(available * 10)
        while low < high:
            mid = (low + high) // 2
            if len(split(mid / 10 + 1e-6)) < sheets:
                high = mid
            else:
                low = mid + 1
        breaks = split(high / 10 + 1e-6)
        return breaks if len(breaks) == sheets - 1 else set()

    def _lights(
        self,
        snapshot: dict[str, Any],
        language: str,
        transliterate: bool,
        width: float,
        planned_duration: int | None,
    ) -> list[Flowable]:
        story: list[Flowable] = []
        blocks = snapshot["blocks"]
        columns = (45, 190, 80, 52, 200, width - 567)
        for block in blocks:
            rows = [
                [
                    paragraph(tr(language, "pdf_col_" + name), 13, bold=True)
                    for name in (
                        "number",
                        "title",
                        "duration",
                        "bpm",
                        "lights",
                        "comment",
                    )
                ]
            ]
            numbers = entry_labels(block["items"])
            for position, item in enumerate(block["items"], 1):
                prefix = numbers[position - 1]
                title = (
                    title_text(
                        pause_title(language, transliterate, label=item.get("pause_label")),
                        transliterate,
                    )
                    if is_pause(item)
                    else title_text(item["title"], transliterate)
                )
                lead_in = item.get("pause_before")
                if lead_in:
                    title = tr(language, "lead_in", time=clock(lead_in)) + "\n" + title
                rows.append(
                    [
                        paragraph(prefix, 16),
                        paragraph(title, 18, bold=True),
                        paragraph(clock(item["duration_seconds"]), 16),
                        paragraph(str(item["bpm"]) if item.get("bpm") else "", 16),
                        paragraph(english_colors(item.get("lights", ""), language), 16),
                        paragraph(english_colors(item.get("comment", ""), language), 14),
                    ]
                )
            table = LongTable(rows, colWidths=columns, repeatRows=1, splitInRow=1)
            table.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#777777")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                    ]
                )
            )
            story += [table, Spacer(1, 22)]
        if planned_duration is not None:
            story.append(
                paragraph(
                    tr(language, "pdf_planned_duration", time=clock(planned_duration)),
                    16,
                    bold=True,
                )
            )
            story.append(Spacer(1, 8))
        story.append(
            paragraph(
                tr(language, "average_pause", time=clock(snapshot["default_pause_seconds"])), 13
            )
        )
        return story
