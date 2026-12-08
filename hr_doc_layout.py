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

from template_utils import (
    BODY_PT, TITLE_PT, SMALL_PT, lh as lh_ratio, font_face_css, page_head_css, merge_on_template, checkbox_svg,
    justify_css, justify_html, nowrap_tokens
)

# เส้นกรอบรอบเอกสาร — ปิดไว้ (หัวกระดาษของบริษัทมีเส้นและลายน้ำอยู่แล้ว กรอบทำให้หน้าแน่นและเสียความกว้างบรรทัด)
FRAME = False

# ระยะบรรทัด (pt จริง): ปกติ ≈ บรรทัดเดี่ยวของ TH Sarabun New 14 ใน Word ; compact สำหรับสัญญาที่ข้อความยาว
_LINE_PT = {False: 18, True: 17.5}
# ระยะเพิ่มระหว่างข้อความสุดท้ายกับช่องลงนามแถวแรก (ผู้ใช้ขอให้ห่างขึ้น 2026-10-06 — เดิม 1mm ชื่อผู้ลงนามคนแรกชิดข้อความเกินไป)
SIGN_GAP = '9mm'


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

    /* ที่ประทับตราบริษัท ข้างช่องลงนามของบริษัท */
    .sg-wrap { display: flex; justify-content: center; align-items: flex-start; gap: 8mm; }
    .sg-wrap .sg { margin: 0; }
    .seal    { width: 30mm; height: 30mm; border: 0.8pt dashed #888; border-radius: 50%%; display: flex; align-items: center;
               justify-content: center; text-align: center; color: #888; font-size: %(small)spt; line-height: 1.2; margin-top: -4mm; }
    tr.seal-row td { padding-top: 3mm; }
    tr.seal-row .seal { margin: 0 auto; }
    """ % {'head': page_head_css(doc_number), 'margin': page_margin, 'small': SMALL_PT, 'pt': BODY_PT, 'lh': lh,
           'frame_css': frame_css, 'gap': '1.6mm' if compact else '2.4mm', 'sgtop': '8.5mm' if compact else '9.5mm', 'sggap': SIGN_GAP, 'lh16': lh_ratio(1.6),
           # ย่อหน้า / ข้อสัญญา / ข้อย่อย จัดชิดขอบสองด้าน (กระจายที่รอยต่อคำไทย)
           'justify': justify_css('p, .cl, .sub')}


# ══════════════════════════════════════════════════════════════════════
# HTML helpers
# ══════════════════════════════════════════════════════════════════════

def checkbox(checked):
    """ช่องตัวเลือก ☐/☒ (SVG) — เดิมใช้อักขระซึ่งขึ้นกับฟอนต์สำรองของเครื่อง"""
    return checkbox_svg(checked, mark='cross')


def option(checked, text):
    return '<div class="opt">' + checkbox(checked) + esc(text) + '</div>'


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
            h += '<td class="lbl">%s</td><td class="val"%s>%s</td>' % (esc(label), width, esc(value) or '&nbsp;')
        h += '</tr></table>'
    return h + '</div>'


SEAL_HTML = '<div class="seal">ประทับตรา<br>บริษัท</div>'


def signatures(cells, seal=False):
    """ช่องลงนาม 2 คอลัมน์ — cells = [(ฐานะ, ชื่อ) | None, …] เรียงซ้าย→ขวา บน→ล่าง ; None = เว้นช่อง
    แถวที่ว่างทั้งแถวถูกตัดออก
    seal = เว้นที่ประทับตราบริษัทให้แถวแรก (ผู้ลงนามฝ่ายบริษัท): คนเดียว → วงกลมข้างช่องลงนาม ; สองคน → แถวของวงกลมใต้ทั้งคู่"""
    def cell(c):
        if not c:
            return '<td></td>'
        role, name = c
        # มีชื่อ → (ชื่อ) ใต้เส้น ; ไม่มีชื่อ → ไม่ใส่วงเล็บว่าง (ตามที่ใช้มาเดิม)
        # ไม่มีชื่อ → วงเล็บพร้อมเส้นประให้เขียนชื่อเอง (เดิมไม่มีที่เขียนชื่อ)
        nm = '<div class="sg-name">(%s)</div>' % (esc(name) if str(name or '').strip() else '<span class="bl"></span>')
        return ('<td><div class="sg"><div class="sg-row"><span class="sg-pre">ลงชื่อ</span><span class="sg-line"></span></div>'
                '%s<div class="sg-role">%s</div></div></td>' % (nm, esc(role)))
    h, first = '<table class="sign">', True
    for i in range(0, len(cells), 2):
        pair = list(cells[i:i + 2]) + [None] * (2 - len(cells[i:i + 2]))
        if not any(pair):
            continue
        if pair[0] and pair[1]:
            h += '<tr>' + cell(pair[0]) + cell(pair[1]) + '</tr>'
            if seal and first:
                h += '<tr class="seal-row"><td colspan="2">' + SEAL_HTML + '</td></tr>'
        else:
            # แถวที่มีผู้ลงนามคนเดียว → อยู่กึ่งกลาง (ไม่ทิ้งช่องว่างครึ่งแถว)
            c = cell(pair[0] or pair[1])
            if seal and first:
                c = c.replace('<td><div class="sg">', '<td><div class="sg-wrap"><div class="sg">', 1).replace('</div></td>', '</div>' + SEAL_HTML + '</div></td>', 1)
            h += '<tr>' + c.replace('<td>', '<td colspan="2">', 1) + '</tr>'
        first = False
    return h + '</table>'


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
            % (build_css(doc_number, compact, frame), esc(title), _justify_blocks(body_html)))


# ซ้อนเนื้อหาทุกหน้าบนหัวกระดาษของบริษัท — ตัวเดียวกับที่หนังสืออื่นใช้ (template_utils.merge_on_template)
merge_multi_page = merge_on_template
