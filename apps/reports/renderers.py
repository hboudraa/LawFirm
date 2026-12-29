import base64
import mimetypes
from io import BytesIO

from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.utils import timezone

from .data import fmt


# ---------------- مساعدات مشتركة ----------------
def logo_data_uri(office):
    if not office.logo:
        return ""
    try:
        with office.logo.open("rb") as fh:
            raw = fh.read()
    except OSError:
        return ""
    mime = mimetypes.guess_type(office.logo.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(raw).decode()}"


def _context(report, user):
    from apps.lawyers.models import LawyerProfile, OfficeSettings

    office = OfficeSettings.load()
    return {"report": report, "office": office, "lawyer": LawyerProfile.load(), "logo_src": logo_data_uri(office),
            "printed_by": user, "printed_at": timezone.localtime(), "fmt": fmt}


# ---------------- PDF (WeasyPrint) ----------------
STATIC_PREFIX = "http://local/static/"


def _ensure_pdf_native_libs():
    """On Windows, WeasyPrint needs GTK/Pango DLLs; look for an existing local runtime."""
    import os
    import sys

    if sys.platform != "win32":
        return
    candidates = [
        r"C:\Program Files\GTK3-Runtime Win64\bin",
        r"C:\Program Files\Inkscape\bin",
        r"C:\Program Files\GIMP 2\bin",
    ]
    for folder in candidates:
        if os.path.isfile(os.path.join(folder, "libgobject-2.0-0.dll")):
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(folder)
                except OSError:
                    pass
            if folder not in os.environ.get("PATH", ""):
                os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")
            return


def _collected(rel):
    """الملفات بعد collectstatic (أسماء مجزّأة في الإنتاج) من STATIC_ROOT دون الخروج منه."""
    from pathlib import Path

    from django.conf import settings

    root = Path(settings.STATIC_ROOT).resolve()
    candidate = (root / rel).resolve()
    return str(candidate) if root in candidate.parents and candidate.is_file() else None


def make_fetcher():
    """جالب موارد مقيَّد: الملفات الثابتة المحلية وصور data: فقط، وأي شيء آخر محجوب (لا طلبات شبكة)."""
    _ensure_pdf_native_libs()
    from weasyprint.urls import URLFetcher, URLFetcherResponse

    class LocalFetcher(URLFetcher):
        def fetch(self, url, headers=None):
            if url.startswith("data:"):
                return super().fetch(url, headers)
            if url.startswith(STATIC_PREFIX):
                rel = url[len(STATIC_PREFIX):].split("?")[0]
                path = None if ".." in rel else (finders.find(rel) or _collected(rel))
                if path:
                    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
                    with open(path, "rb") as fh:
                        return URLFetcherResponse(url, body=fh.read(), headers={"Content-Type": mime})
            raise ValueError(f"محجوب: {url}")

    return LocalFetcher(allowed_protocols={"data", "http"})


def html_to_pdf(html):
    _ensure_pdf_native_libs()
    from weasyprint import HTML

    return HTML(string=html, base_url="http://local/", url_fetcher=make_fetcher()).write_pdf()


def to_pdf(report, user):
    return html_to_pdf(render_to_string("reports/pdf.html", _context(report, user)))


# ---------------- Excel ----------------
def to_xlsx(report, user):
    from datetime import date, datetime
    from decimal import Decimal

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    ctx = _context(report, user)
    wb = Workbook()
    ws = wb.active
    ws.title = report.title[:31]
    ws.sheet_view.rightToLeft = True
    head_fill = PatternFill("solid", fgColor="0F2A4A")
    head_font = Font(bold=True, color="FFFFFF")
    right = Alignment(horizontal="right", vertical="top", wrap_text=True)
    widths = {}

    def put(row, col, value, bold=False, fill=None, font=None):
        cell = ws.cell(row=row, column=col)
        if isinstance(value, Decimal):
            cell.value, cell.number_format = float(value), "#,##0.00"
        elif isinstance(value, datetime):
            cell.value = timezone.make_naive(value) if timezone.is_aware(value) else value
            cell.number_format = "DD/MM/YYYY HH:MM"
        elif isinstance(value, date):
            cell.value, cell.number_format = value, "DD/MM/YYYY"
        elif isinstance(value, bool):
            cell.value = "نعم" if value else "لا"
        else:
            cell.value = "—" if value in (None, "") else str(value)
        cell.alignment = right
        if bold:
            cell.font = Font(bold=True)
        if fill:
            cell.fill = fill
        if font:
            cell.font = font
        text = fmt(value)
        widths[col] = max(widths.get(col, 8), min(len(text) + 2, 60))

    r = 1
    put(r, 1, ctx["office"].name, font=Font(bold=True, size=14)); r += 1
    put(r, 1, report.title, font=Font(bold=True, size=13)); r += 1
    if report.subtitle:
        put(r, 1, report.subtitle); r += 1
    for k, v in report.meta:
        put(r, 1, k, bold=True); put(r, 2, v); r += 1
    r += 1
    for sec in report.sections:
        put(r, 1, sec.title, font=Font(bold=True, size=12, color="0F2A4A")); r += 1
        for k, v in sec.kv:
            put(r, 1, k, bold=True); put(r, 2, v); r += 1
        if sec.headers:
            for i, h in enumerate(sec.headers, 1):
                put(r, i, h, fill=head_fill, font=head_font)
            r += 1
            if not sec.rows:
                put(r, 1, sec.empty_text); r += 1
            for row in sec.rows:
                for i, v in enumerate(row, 1):
                    put(r, i, v)
                r += 1
        for k, v in sec.totals:
            put(r, 1, k, bold=True); put(r, 2, v, bold=True); r += 1
        r += 1
    put(r, 1, f"طُبع بتاريخ {fmt(ctx['printed_at'])} — {user}")
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = w
    if report.landscape:
        ws.page_setup.orientation = "landscape"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------- Word ----------------
def to_docx(report, user):
    import re

    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    ctx = _context(report, user)
    doc = Document()
    sec0 = doc.sections[0]
    if report.landscape:
        sec0.orientation = WD_ORIENT.LANDSCAPE
        sec0.page_width, sec0.page_height = sec0.page_height, sec0.page_width
    for side in ("left_margin", "right_margin"):
        setattr(sec0, side, Cm(1.8))
    FONT = "Arial"
    ARABIC = re.compile(r"([\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]+)")

    def split_bidi(text):
        """تجزئة النص إلى مقاطع عربية (RTL) وأرقام/لاتيني (LTR) حتى لا تقلب Word الأرقام."""
        parts = [p for p in ARABIC.split(str(text)) if p]
        # إلحاق المسافات المنفردة بالمقطع السابق أو التالي بدل تركها run مستقلاً
        merged = []
        for part in parts:
            if part.isspace() and merged:
                merged[-1] += part
            else:
                merged.append(part)
        if len(merged) > 1 and merged[-1].isspace():
            merged[-2] += merged[-1]
            merged.pop()
        return [(part, bool(ARABIC.search(part))) for part in merged]

    def styled_run(run, size=10, bold=False, color=None, ltr=False):
        run.font.size, run.font.bold = Pt(size), bold
        run.font.name = FONT
        rpr = run._r.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.append(fonts)
        fonts.set(qn("w:ascii"), FONT)
        fonts.set(qn("w:hAnsi"), FONT)
        fonts.set(qn("w:cs"), FONT)
        rtl = OxmlElement("w:rtl")
        if ltr:
            rtl.set(qn("w:val"), "0")  # اتجاه LTR صريح للأرقام والرموز اللاتينية
        rpr.append(rtl)
        if bold:
            rpr.append(OxmlElement("w:bCs"))
        if color:
            run.font.color.rgb = RGBColor.from_string(color)

    def add_bidi_text(p, text, size=10, bold=False, color=None):
        for chunk, is_arabic in split_bidi(text):
            styled_run(p.add_run(chunk), size, bold, color, ltr=not is_arabic)

    def para(text, size=10, bold=False, color=None, align=WD_ALIGN_PARAGRAPH.LEFT, container=None):  # في الفقرات RTL تعني LEFT بداية السطر (اليمين)
        p = (container or doc).add_paragraph()
        p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        p.alignment = align
        add_bidi_text(p, text, size, bold, color)
        if size >= 12:
            p.paragraph_format.space_before = Pt(12)
        return p

    def table(rows, header=None, widths=None):
        ncols = len(header or rows[0])
        t = doc.add_table(rows=0, cols=ncols)
        t.style = "Table Grid"
        t._tbl.tblPr.append(OxmlElement("w:bidiVisual"))
        if header:
            cells = t.add_row().cells
            for c, h in zip(cells, header):
                c.text = ""
                cp = c.paragraphs[0]
                cp._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
                add_bidi_text(cp, str(h), 10, True, "FFFFFF")
                tcpr = c._tc.get_or_add_tcPr()
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "0F2A4A")
                tcpr.append(shd)
        for row in rows:
            cells = t.add_row().cells
            for c, v in zip(cells, row):
                c.text = ""
                cp = c.paragraphs[0]
                cp._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
                add_bidi_text(cp, fmt(v), 10)
        return t

    office, lawyer = ctx["office"], ctx["lawyer"]
    para(office.name, 15, True, "0F2A4A")
    info = " — ".join(x for x in (office.address, office.phone_1, office.email) if x)
    if info:
        para(info, 9)
    if lawyer.full_name:
        para(f"الأستاذ(ة) {lawyer.full_name}" + (f" — {lawyer.bar_council}" if lawyer.bar_council else ""), 9)
    para(report.title, 16, True, align=WD_ALIGN_PARAGRAPH.CENTER)
    if report.subtitle:
        para(report.subtitle, 12, align=WD_ALIGN_PARAGRAPH.CENTER)
    if report.meta:
        table([[k, v] for k, v in report.meta])
    for sec in report.sections:
        para(sec.title, 12, True, "0F2A4A")
        if sec.kv:
            table([[k, v] for k, v in sec.kv])
        if sec.headers:
            if sec.rows:
                table(sec.rows, sec.headers)
            else:
                para(sec.empty_text, 10, color="666666")
        for k, v in sec.totals:
            para(f"{k}: {fmt(v)}", 10, True)
    para(f"طُبع بتاريخ {fmt(ctx['printed_at'])} — {user}", 8, color="666666")
    if office.footer_text:
        para(office.footer_text, 8, color="666666", align=WD_ALIGN_PARAGRAPH.CENTER)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def pdf_response(request, template, context, filename):
    """يصيّر قالب طباعة مستقلاً إلى PDF (للوصلات): الشعار مضمَّن كـ data URI وبلا أزرار."""
    from django.http import HttpResponse

    ctx = {**context, "pdf_mode": True, "logo_src": logo_data_uri(context["office"])}
    html = render_to_string(template, ctx, request=request)
    resp = HttpResponse(html_to_pdf(html), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{filename}.pdf"'
    resp["X-Content-Type-Options"] = "nosniff"
    return resp
