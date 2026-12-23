#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hr_doc_layout.py — โครงหน้าร่วมของ "หนังสือตักเตือนพนักงาน" และ "สัญญาฝึกอบรม"
═══════════════════════════════════════════════════════════════════════════════
  • ตัวอักษร TH Sarabun New 14 (ขนาดแบบ Word — ดู template_utils.th_pt) ชื่อเอกสาร 16 ตัวหนา
  • ไม่มีเส้นกรอบรอบเอกสาร (FRAME = False) — เปิดกรอบคืนได้ด้วยการตั้ง FRAME = True
  • เนื้อหาไหลต่อเนื่องข้ามหน้า ; เลขที่หนังสือ + "หน้า x / y" อยู่ที่ขอบบนทุกหน้า (@page margin box)
  • หัวข้อไม่ถูกทิ้งไว้ท้ายหน้า และช่องลงนามไม่ถูกตัดข้ามหน้า
  • ช่องข้อมูล: ป้าย + ค่าบนเส้นประ ; ช่องลงนาม: "ลงชื่อ ........ " / (ชื่อ) / ฐานะ

ถ้อยคำของเอกสารอยู่ในไฟล์ generate_*.py ตามเดิม — ไฟล์นี้มีเฉพาะการจัดหน้า
"""

import re

from doc_texts import S
from template_utils import (
    BODY_PT, TITLE_PT, SMALL_PT, th_pt, lh as lh_ratio, font_face_css, page_head_css, merge_on_template, checkbox_svg,
    justify_css, justify_html, nowrap_tokens
)

# เส้นกรอบรอบเอกสาร — ปิดไว้ (หัวกระดาษของบริษัทมีเส้นและลายน้ำอยู่แล้ว กรอบทำให้หน้าแน่นและเสียความกว้างบรรทัด)
FRAME = False

# ระยะบรรทัด (pt จริง): ปกติ ≈ บรรทัดเดี่ยวของ TH Sarabun New 14 ใน Word ; compact สำหรับสัญญาที่ข้อความยาว
_LINE_PT = {False: 18, True: 17.5}
# ระยะเพิ่มระหว่างข้อความสุดท้ายกับช่องลงนามแถวแรก (ผู้ใช้ขอให้ห่างขึ้น 2026-10-06 — เดิม 1mm ชื่อผู้ลงนามคนแรกชิดข้อความเกินไป)
SIGN_GAP = '9mm'
# ความสูงบรรทัดของช่องลงนาม (มม.) — table.sign td ใช้ line-height lh(1.6) ที่ BODY_PT ; ช่องลงนาม = 3 บรรทัด (ลงชื่อ / ชื่อ / ฐานะ)
_SIGN_LINE_MM = BODY_PT * lh_ratio(1.6) * 25.4 / 72


def esc(s):
    """HTML-escape"""
    return (str('' if s is None else s).replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


# ══════════════════════════════════════════════════════════════════════
# CSS
# ══════════════════════════════════════════════════════════════════════

def build_css(doc_number='', compact=False, frame=None):
    """CSS ของเอกสาร — compact = ระยะบรรทัด/ย่อหน้าแน่นขึ้น (สัญญาที่ข้อความยาว) ; frame = มีเส้นกรอบ (ค่าเริ่มต้นตาม FRAME)"""
    frame = FRAME if frame is None else frame
    lh = round(_LINE_PT[bool(compact)] / BODY_PT, 3)
    if frame:
        page_margin = '27mm 18mm 24mm 22mm'
        frame_css = """
    .frame { border: 1pt solid #262626; padding: 5mm 8mm 6mm; box-decoration-break: clone; }
    .band  { margin: -5mm -8mm 5mm; padding: 3.5mm 8mm 3mm; background: #eef1f5; border-bottom: 0.8pt solid #262626;
             text-align: center; font-size: %(title)spt; font-weight: bold; page-break-after: avoid; }
    .lead  { margin: 0 0 3mm; padding-bottom: 2.5mm; border-bottom: 0.5pt solid #c9ced6; }
    .box   { border: 0.8pt solid #9aa0a8; border-radius: 1.5pt; background: #fafafa; padding: 3mm 5mm 1mm; margin: 0 0 4mm;
             min-height: 20mm; box-decoration-break: clone; }
    .note  { border-left: 2pt solid #9aa0a8; background: #f5f6f8; padding: 3mm 5mm 1mm; margin: 0 0 4mm; page-break-inside: avoid; }
    .note p { text-indent: 0; }
    """ % {'title': TITLE_PT}
    else:
        # ขอบกระดาษชุดเดียวกับหนังสือทั่วไป — เว้นที่ให้โลโก้บนขวาและแถบที่อยู่ด้านล่างของหัวกระดาษ
        page_margin = '30mm 20mm 25mm 25mm'
        frame_css = """
    .frame { }
    .band  { margin: 0 0 5mm; text-align: center; font-size: %(title)spt; font-weight: bold; page-break-after: avoid; }
    .lead  { margin: 0 0 3mm; }
    .box   { margin: 0 0 3mm; }
    .note  { margin: 0 0 3mm; page-break-inside: avoid; }
    """ % {'title': TITLE_PT}

    return font_face_css() + """
    @page {
        size: A4;
        margin: %(margin)s;
        @top-left {
            content: %(head)s;
            font-family: 'THSarabunNew', 'TH Sarabun New', sans-serif; font-size: %(small)spt; color: #333;
            white-space: pre; vertical-align: bottom; padding-bottom: 2.5mm;
        }
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: 'THSarabunNew', 'TH Sarabun New', sans-serif; font-size: %(pt)spt; line-height: %(lh)s; color: #000; }
    %(frame_css)s
    p        { margin: 0 0 %(gap)s; text-indent: 10mm; text-align: left; word-wrap: break-word; orphans: 2; widows: 2; }
    .nw      { white-space: nowrap; }                 /* ชื่อบริษัท / ที่อยู่ ไม่ถูกตัดกลางคำ */
    %(justify)s
    .keep    { page-break-inside: avoid; }            /* ย่อหน้าท้าย + ช่องลงนาม อยู่หน้าเดียวกัน (ไม่มีหน้าลายเซ็นที่ไม่มีข้อความ) */
    p.flush  { text-indent: 0; }
    p.li     { padding-left: 16mm; text-indent: -6mm; }   /* รายการ: เลขเริ่มตรงย่อหน้า บรรทัดต่อเยื้องตรงข้อความ (paragraphs) */
    .pgap    { height: 2mm; }                          /* บรรทัดว่างในข้อความที่ผู้ใช้พิมพ์ */
    .sec     { font-weight: bold; text-decoration: underline; margin: 3mm 0 1.5mm; page-break-after: avoid; }
    .ul      { text-decoration: underline; }

    /* ช่องข้อมูล: ป้าย + ค่าบนเส้นประ */
    .fieldset { margin: 0 0 2mm; page-break-inside: avoid; }
    table.fields { width: 100%%; border-collapse: collapse; }
    table.fields td { padding: 0.6mm 2mm 0; vertical-align: bottom; line-height: %(lh16)s; }
    table.fields td.lbl { font-weight: bold; white-space: nowrap; width: 1%%; padding-left: 0; padding-right: 2.5mm; }   /* ป้ายกว้างเท่าข้อความ ไม่ล้นทับค่า */
    table.fields td.val + td.lbl { padding-left: 5mm; }
    table.fields td.val { border-bottom: 0.6pt dotted #777; word-wrap: break-word; }
    /* field_grid: ความกว้างตาม <col> — ป้ายไม่บังคับกว้างเท่าข้อความ ; แถวถัดไปมีระยะห่างเท่าตารางแยกแถวเดิม */
    table.fgrid { table-layout: fixed; }
    table.fgrid td.lbl { width: auto; white-space: nowrap; }
    table.fgrid td.val + td.lbl { padding-left: 3mm; }

    /* ตัวเลือก ☐/☒ — วาดด้วย SVG ไม่ขึ้นกับฟอนต์ */
    .opt { margin: 0.6mm 0 0.6mm 12mm; padding-left: 7mm; text-indent: -7mm; page-break-inside: avoid; }
    .opt svg { width: 3.6mm; height: 3.6mm; vertical-align: -0.5mm; margin-right: 3.4mm; }

    /* ข้อสัญญา */
    .cl   { margin: 0 0 %(gap)s; text-indent: 0; }
    .cl b { margin-right: 1.5mm; }
    .sub  { margin: 0 0 %(gap)s 12mm; padding-left: 6.8mm; text-indent: -6.8mm; }

    /* ช่องลงนาม: เว้นที่เหนือเส้นให้ลงลายมือชื่อ ; สองคอลัมน์ห่างกันชัดเจน
       margin-top = ระยะเพิ่มระหว่างข้อความสุดท้ายกับช่องลงนามแถวแรก (SIGN_GAP) */
    table.sign { width: 100%%; border-collapse: collapse; margin-top: %(sggap)s; page-break-inside: avoid; }
    table.sign td { width: 50%%; padding: %(sgtop)s 0 0; vertical-align: top; line-height: %(lh16)s; }
    table.sign td[colspan] { width: 100%%; }
    .sg      { width: 66mm; margin: 0 auto; }
    .sg-row  { white-space: nowrap; }
    .sg-pre  { display: inline-block; width: 11mm; }
    .sg-line { display: inline-block; width: 55mm; border-bottom: 0.6pt dotted #333; height: 5mm; }
    .sg-name { margin-left: 11mm; width: 55mm; text-align: center; padding-top: 0.3mm; }
    .sg-name .bl { width: 46mm; }
    .sg-role { margin-left: 11mm; width: 55mm; text-align: center; }

    /* ช่องว่างให้เขียนเองภายหลัง (ค่าที่ยังไม่กรอกตอนสร้าง) */
    .bl      { display: inline-block; border-bottom: 0.6pt dotted #555; height: 1.05em; vertical-align: baseline; }

    /* ที่ประทับตราบริษัท — แถวของตัวเองเหนือผู้มีอำนาจลงนาม (ผู้ใช้กำหนด 2026-12-16)
       วงกลมอยู่ตรงกลางเส้นลงชื่อของคอลัมน์ (เส้นเริ่มหลัง "ลงชื่อ" 11mm → เลื่อนขวาครึ่งหนึ่ง 5.5mm)
       แถวถัดไปยังมีระยะ %(sgtop)s เหนือเส้นให้ลงลายมือชื่อ วงกลมจึงไม่ทับที่เซ็น
       ข้อความในวงกลมห่อด้วย <span> — ข้อความตรงในกล่อง flex ถูก WeasyPrint วาง "ประทับตรา" กับ "บริษัท" เรียงกันบรรทัดเดียว */
    .seal    { width: 30mm; height: 30mm; border: 0.8pt dashed #888; border-radius: 50%%; display: flex; align-items: center;
               justify-content: center; text-align: center; color: #888; font-size: %(sealpt)spt; line-height: 1.2; }
    table.sign tr.seal-row td { padding-top: 0; }
    tr.seal-row .seal { margin: 0 auto; position: relative; left: 5.5mm; }
    /* กรรมการคนเดียว + มีหัวหน้างาน: ตราอยู่ขวาช่องกรรมการ (ผู้ใช้สั่ง 2026-12-16) — ช่องลงนามคงอยู่กลางหน้า
       วงกลมลอย (absolute) กึ่งกลางแนวตั้งของช่องลงนาม ; padding-bottom = ส่วนที่ยื่นต่ำกว่าช่อง ไม่ทับที่เซ็นของแถวถัดไป */
    .sg-seal { position: relative; padding-bottom: %(sealdrop).1fmm; }
    .sg-seal .seal { position: absolute; left: 100%%; top: %(sealtop).1fmm; margin-left: 8mm; }
    """ % {'head': page_head_css(doc_number), 'margin': page_margin, 'small': SMALL_PT, 'pt': BODY_PT, 'lh': lh,
           'frame_css': frame_css, 'gap': '1.6mm' if compact else '2.4mm', 'sgtop': '8.5mm' if compact else '9.5mm', 'sggap': SIGN_GAP, 'lh16': lh_ratio(1.6),
           # ที่ประทับตรา: ตัวอักษรขนาดเดียวกับวงกลมของหนังสือมอบอำนาจ (signature_stamp, 12) — เดิม SMALL_PT (8, ขนาดข้อความขอบกระดาษ) เล็กจนอ่านยาก
           'sealpt': th_pt(12), 'sealtop': (3 * _SIGN_LINE_MM - 30) / 2, 'sealdrop': (30 - 3 * _SIGN_LINE_MM) / 2,
           # ย่อหน้า / ข้อสัญญา / ข้อย่อย จัดชิดขอบสองด้าน (กระจายที่รอยต่อคำไทย)
           'justify': justify_css('p, .cl, .sub')}


# ══════════════════════════════════════════════════════════════════════
# HTML helpers
# ══════════════════════════════════════════════════════════════════════

def checkbox(checked):
    """ช่องตัวเลือก ☐/☒ (SVG) — เดิมใช้อักขระซึ่งขึ้นกับฟอนต์สำรองของเครื่อง"""
    return checkbox_svg(checked, mark='cross')


def option(checked, text):
    return '<div class="opt">' + checkbox(checked) + S(text, text) + '</div>'


_LIST_RE = re.compile(r'^(?:\d{1,3}[.)]|\(\d{1,3}\)|[-•*]|[ก-ฮ][.)])\s+')


def paragraphs(text, cls=''):
    """ข้อความหลายบรรทัด → <p> ต่อบรรทัด ; บรรทัดว่าง = เว้นระยะ (ติดกันหลายบรรทัดนับเป็นหนึ่ง · ต้น/ท้ายข้อความไม่นับ)
    บรรทัดที่ขึ้นต้นด้วย 1. / (1) / ก. / - / • = รายการเลขแขวน (บรรทัดที่ตัดต่อเยื้องตรงข้อความ)
    เดิมบรรทัดว่างถูกข้าม (ผู้ใช้เว้นย่อหน้าไว้แต่ PDF ชิดกัน) และรายการเยื้องแบบย่อหน้าธรรมดา"""
    out, gap = [], False
    for ln in str(text or '').split('\n'):
        ln = ln.strip()
        if not ln:
            gap = bool(out)
            continue
        if gap:
            out.append('<div class="pgap"></div>')
            gap = False
        c = ' '.join(x for x in (cls, 'li' if _LIST_RE.match(ln) else '') if x)
        out.append('<p%s>%s</p>' % ((' class="%s"' % c) if c else '', esc(ln)))
    return '\n'.join(out)


def blank(value, width='30mm'):
    """ค่าในย่อหน้า — ว่าง = เส้นประให้เขียนเองภายหลัง (เดิมว่างแล้วข้อความชิดกันไม่มีที่เขียน)"""
    v = str('' if value is None else value).strip()
    return esc(v) if v else '<span class="bl" style="width:%s"></span>' % width


def fields(rows):
    """ช่องข้อมูล (ป้าย + ค่าบนเส้นประ) — rows = [[(ป้าย, ค่า), (ป้าย, ค่า, 'กว้าง')…], …] แถวละ 1–3 คู่
    แต่ละแถวจัดความกว้างของตัวเอง: ป้ายกว้างเท่าข้อความ ค่าได้ที่เหลือ (ระบุความกว้างของค่าเองได้ เช่น '16mm')
    เดิมทุกแถวใช้คอลัมน์ชุดเดียวกัน — ป้ายยาว ("เลขประจำตัวประชาชน") ทำให้ช่องชื่อ/ตำแหน่งแคบจนขึ้นบรรทัดใหม่"""
    h = '<div class="fieldset">'
    for row in rows:
        h += '<table class="fields"><tr>'
        for item in row:
            label, value = item[0], item[1]
            width = (' style="width:%s"' % item[2]) if len(item) > 2 and item[2] else ''
            h += '<td class="lbl">%s</td><td class="val"%s>%s</td>' % (S(label, label), width, esc(value) or '&nbsp;')
        h += '</tr></table>'
    return h + '</div>'


# ความกว้างพื้นที่เนื้อหา (มม.) — A4 210 ลบขอบซ้าย/ขวาของหน้า (ไม่มีกรอบ: 25 + 20) ; มีกรอบ: ขอบ 22 + 18 และ padding กรอบ 8 + 8
_CONTENT_MM = 154 if FRAME else 165


# ช่องข้อมูลพนักงาน (สัญญาฝึกอบรม / หนังสือตักเตือน) — (ป้าย, ค่า, กว้างป้าย, กว้างค่า) มม. ; None = ที่เหลือของแถว
#   ป้ายกว้างพอข้อความตัวหนา + ระยะ ; เลขบัตร 13 หลักแบบมีขีด ≈ 27 มม.
#   รหัสพนักงาน 20 มม. (ผู้ใช้สั่งบีบ 2026-12-16 — ที่เหลือให้ตำแหน่ง / แผนก)
def emp_row_name(name, age=None, idc=''):
    """ชื่อ · อายุ (ถ้ามี) · เลขประจำตัวประชาชน"""
    return ([('ชื่อ', name, 15, None)] + ([('อายุ', age, 13, 14)] if age is not None else [])
            + [('เลขประจำตัวประชาชน', idc, 35, 32)])


def emp_row_job(pos, dept, code):
    """ตำแหน่ง · แผนก · รหัสพนักงาน"""
    return [('ตำแหน่ง', pos, 15, None), ('แผนก', dept, 14, 47), ('รหัสพนักงาน', code, 23, 20)]


def emp_row_wide(label, value):
    return [(label, value, 15, None)]


def field_grid(rows, width=_CONTENT_MM):
    """ช่องข้อมูลหลายแถวในตารางเดียว — แต่ละแถวกำหนดความกว้างของตัวเอง (ป้าย + ค่า, มม.) ; ค่า None = ที่เหลือของแถว
    ขอบเขตของทุกแถวรวมเป็นคอลัมน์ชุดเดียว (ช่องหนึ่งครอบหลายคอลัมน์ได้) ช่องแรกและขอบขวาจึงตรงกันทุกแถว
    rows = [[(ป้าย, ค่า, กว้างป้าย, กว้างค่า | None), …], …]"""
    spans = []
    for row in rows:
        fixed = sum(it[2] + (it[3] or 0) for it in row)
        flex = max(width - fixed, 10) / max(sum(1 for it in row if it[3] is None), 1)
        x, cells = 0.0, []
        for label, value, lw, vw in row:
            vw = flex if vw is None else vw
            cells.append(('lbl', label, x, x + lw))
            cells.append(('val', value, x + lw, x + lw + vw))
            x += lw + vw
        spans.append(cells)
    edges = sorted({round(e, 2) for cells in spans for c in cells for e in (c[2], c[3])})
    h = '<div class="fieldset"><table class="fields fgrid"><colgroup>'
    h += ''.join('<col style="width:%.2fmm">' % (b - a) for a, b in zip(edges, edges[1:])) + '</colgroup>'
    for cells in spans:
        h += '<tr>'
        for kind, text, a, b in cells:
            n = edges.index(round(b, 2)) - edges.index(round(a, 2))
            cs = (' colspan="%d"' % n) if n > 1 else ''
            if kind == 'lbl':
                h += '<td class="lbl"%s>%s</td>' % (cs, S(text, text))
            else:
                h += '<td class="val"%s>%s</td>' % (cs, esc(text) or '&nbsp;')
        h += '</tr>'
    return h + '</table></div>'


def _seal():
    return '<div class="seal"><span>%s</span></div>' % S('seal', 'ประทับตรา\nบริษัท')


SEAL = 'seal'   # ตำแหน่งที่ประทับตราในแถวของ signatures()


def _sign_cell(c, colspan=False):
    td = '<td colspan="2">' if colspan else '<td>'
    if not c:
        return td + '</td>'
    if c == SEAL:
        return td + _seal() + '</td>'
    role, name, beside = (tuple(c) + (False,))[:3]   # beside = ตราอยู่ขวาช่องนี้
    # ไม่มีชื่อ → วงเล็บพร้อมเส้นประให้เขียนชื่อเอง
    nm = '<div class="sg-name">(%s)</div>' % (esc(name) if str(name or '').strip() else '<span class="bl"></span>')
    return (td + '<div class="sg%s"><div class="sg-row"><span class="sg-pre">%s</span><span class="sg-line"></span></div>'
            '%s<div class="sg-role">%s</div>%s</div></td>' % (' sg-seal' if beside else '', S('ลงชื่อ', 'ลงชื่อ'), nm, S(role, role), _seal() if beside else ''))


def signatures(rows):
    """ช่องลงนาม 2 คอลัมน์ — rows = [[ซ้าย, ขวา] | [กลาง], …] ; ช่อง = (ฐานะ, ชื่อ) | SEAL (ที่ประทับตรา) | None (เว้นว่าง)
    แถวที่ว่างทั้งแถวถูกตัดออก ; แถว [ซ้าย, ขวา] ที่มีคนเดียวคงตำแหน่งซ้าย/ขวาไว้ (ไม่ย้ายไปกลาง)"""
    h = '<table class="sign">'
    for row in rows:
        row = list(row)
        if not any(row):
            continue
        cls = ' class="seal-row"' if SEAL in row else ''
        if len(row) == 1:
            h += '<tr%s>%s</tr>' % (cls, _sign_cell(row[0], colspan=True))
        else:
            h += '<tr%s>%s%s</tr>' % (cls, _sign_cell(row[0]), _sign_cell(row[1]))
    return h + '</table>'


def hr_signatures(company, employee, supervisor='', witnesses=('', ''), company_role='นายจ้าง/บริษัท', seal=True):
    """ช่องลงนามของเอกสารพนักงาน (สัญญาฝึกอบรม / หนังสือตักเตือน) — ผู้ใช้กำหนด 2026-12-16
    company = ชื่อกรรมการผู้มีอำนาจลงนาม 1–2 คน ; supervisor ว่าง = ไม่มีช่องหัวหน้างาน
    ตราอยู่เหนือผู้มีอำนาจลงนาม ยกเว้นกรรมการคนเดียวที่มีหัวหน้างาน: ตราอยู่ขวาช่องกรรมการ

      กรรมการ 1 · ไม่มีหัวหน้างาน : [ตรา | –] → [กรรมการ | พนักงาน] → [พยาน | พยาน]
      กรรมการ 1 · มีหัวหน้างาน   : [กรรมการ + ตราทางขวา] → [พนักงาน | หัวหน้างาน] → [พยาน | พยาน]
      กรรมการ 2 · ไม่มีหัวหน้างาน : [ตรา] → [กรรมการ 1 | กรรมการ 2] → [พนักงาน] → [พยาน | พยาน]
      กรรมการ 2 · มีหัวหน้างาน   : [ตรา] → [กรรมการ 1 | กรรมการ 2] → [พนักงาน | หัวหน้างาน] → [พยาน | พยาน]
    ([a | b] = ซ้าย | ขวา ; [a] = กลางหน้า)"""
    names = [str(n or '').strip() for n in (company if isinstance(company, (list, tuple)) else [company])]
    names = ([names[0]] + [n for n in names[1:] if n])[:2] or ['']   # คนที่ 1 มีช่องเสมอ (ว่าง = เส้นประให้เขียนชื่อ) ; คนที่ 2 เฉพาะที่ระบุ
    sup = str(supervisor or '').strip()
    emp = ('พนักงาน', employee)
    wit = [('พยาน', (list(witnesses) + ['', ''])[0]), ('พยาน', (list(witnesses) + ['', ''])[1])]
    if len(names) == 2:
        rows = [[SEAL] if seal else [None],
                [(company_role, names[0]), (company_role + ' (คนที่ 2)', names[1])],
                [emp, ('หัวหน้างาน', sup)] if sup else [emp]]
    elif sup:
        rows = [[(company_role, names[0], seal)], [emp, ('หัวหน้างาน', sup)]]
    else:
        rows = [[SEAL, None] if seal else [None], [(company_role, names[0]), emp]]
    return signatures(rows + [wit])


def nowrap(text):
    """ชื่อบริษัท / ที่อยู่ — ไม่ตัดกลางคำ (template_utils.nowrap_tokens)"""
    return nowrap_tokens(text)


# บล็อกข้อความที่จัดชิดขอบสองด้าน: <p>, ข้อสัญญา (.cl), ข้อย่อย (.sub)
_JUSTIFY_BLOCK = re.compile(r'(<p\b[^>]*>|<div class="(?:cl|sub)">)(.*?)(</p>|</div>)', re.S)


def _justify_blocks(body_html):
    return _JUSTIFY_BLOCK.sub(lambda m: m.group(1) + justify_html(m.group(2)) + m.group(3), body_html)


def document(title, body_html, doc_number='', compact=False, frame=None):
    """เอกสารเต็ม: ชื่อเอกสาร + เนื้อหา (มี/ไม่มีเส้นกรอบตาม FRAME)"""
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>%s</style></head><body>'
            '<div class="frame"><div class="band">%s</div>%s</div></body></html>'
            % (build_css(doc_number, compact, frame), S(title, title), _justify_blocks(body_html)))


# ซ้อนเนื้อหาทุกหน้าบนหัวกระดาษของบริษัท — ตัวเดียวกับที่หนังสืออื่นใช้ (template_utils.merge_on_template)
merge_multi_page = merge_on_template
