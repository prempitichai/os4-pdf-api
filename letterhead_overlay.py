#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
letterhead_overlay.py — วาง PDF ที่สร้างที่อื่นลงบนหัวกระดาษบริษัท [2026-11-25]
POST /letterhead_overlay  { pdfBase64, entityKey } → { success, pdfBase64, pages }
ใช้กับ: รายงานการประชุม (GAS แปลงจาก Google Docs เป็น PDF แล้วส่งมา) — ได้โลโก้ / ลายน้ำ 12% / ท้ายกระดาษ
ชุดเดียวกับหนังสืออื่นของระบบ (merge_on_template) ; รับเฉพาะไฟล์ PDF ไม่ดึง URL ใด ๆ
POST /letterhead_blank  { entityKey, format: 'pdf' | 'docx' } → { success, fileBase64 }  [2026-12-24]
กระดาษหัวบริษัทเปล่า 1 หน้า — ไฟล์เดียวกับที่ใช้ซ้อนทุกเอกสาร ; Word = ภาพหัวกระดาษเต็มหน้าอยู่หลังข้อความ (ในส่วนหัว จึงขึ้นทุกหน้า)
"""

import base64
import binascii
import logging
import os
import re
from io import BytesIO
from flask import request, jsonify
from pypdf import PdfReader, PdfWriter
from template_utils import merge_on_template, own_template, _letterhead_bytes

logger = logging.getLogger(__name__)
_MAX_BYTES = 15 * 1024 * 1024
# พื้นหลังสีขาวเต็มหน้าที่ Google Docs ใส่ใน PDF ("1 1 1 rg … 0 0 794 1123 re f") — ทับหัวกระดาษ / ลายน้ำจนมองไม่เห็น
_WHITE_PAGE = re.compile(rb'1 1 1 rg\s+(?:/[\w.]+ gs\s+)?0 0 ([\d.]+) ([\d.]+) re\s+f(?![\w*])')


def strip_page_background(pdf_bytes):
    """ลบสี่เหลี่ยมสีขาวเต็มหน้า (เริ่มที่ 0,0 กว้าง ≥ 500 สูง ≥ 700 หน่วย) หน้าละครั้ง — ไม่พบ = คืนไฟล์เดิม"""
    w = PdfWriter(clone_from=PdfReader(BytesIO(pdf_bytes)))
    hit = False
    for page in w.pages:
        cs = page.get_contents()
        if cs is None:
            continue
        data = cs.get_data()
        m = _WHITE_PAGE.search(data)
        if not m or float(m.group(1)) < 500 or float(m.group(2)) < 700:
            continue
        cs.set_data(data[:m.start()] + data[m.end():])
        page.replace_contents(cs)
        hit = True
    if not hit:
        return pdf_bytes
    out = BytesIO()
    w.write(out)
    return out.getvalue()


def blank_pdf(entity_key):
    """หัวกระดาษเปล่า (PDF) ; บริษัทที่ยังไม่มีหัวกระดาษของตัวเอง → None (ไม่ให้หัวกระดาษของบริษัทอื่นไปใช้ผิด)"""
    tpl = own_template(entity_key)
    return _letterhead_bytes(os.path.join(os.path.dirname(os.path.abspath(__file__)), tpl)) if tpl else None


def blank_docx(pdf_bytes):
    """Word A4 พร้อมพิมพ์: ขอบกระดาษ / ฟอนต์เดียวกับเอกสารของระบบ + ภาพหัวกระดาษ 300 dpi หลังข้อความทุกหน้า"""
    import pypdfium2
    from docx import Document
    from docx.enum.text import WD_LINE_SPACING
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Mm, Pt
    png = BytesIO()
    pypdfium2.PdfDocument(pdf_bytes)[0].render(scale=300 / 72).to_pil().convert('RGB').save(png, 'PNG', optimize=True)
    d, sec = Document(), None
    sec = d.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.top_margin, sec.right_margin, sec.bottom_margin, sec.left_margin = Mm(30), Mm(20), Mm(25), Mm(25)
    sec.header_distance = sec.footer_distance = Mm(5)
    st = d.styles['Normal']
    st.font.name, st.font.size = 'TH Sarabun New', Pt(14)
    rpr = st.element.get_or_add_rPr()
    for a in ('w:cs', 'w:eastAsia', 'w:hAnsi'):
        rpr.rFonts.set(qn(a), 'TH Sarabun New')
    rpr.append(parse_xml('<w:szCs %s w:val="28"/>' % nsdecls('w')))   # ขนาดของตัวอักษรไทย (complex script)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    inline = sec.header.paragraphs[0].add_run().add_picture(png, width=Mm(210), height=Mm(297))._inline
    anchor = parse_xml(
        '<wp:anchor %s distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" behindDoc="1" locked="1" layoutInCell="1" allowOverlap="1">'
        '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
        '<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV></wp:anchor>' % nsdecls('wp'))
    for el in list(inline):
        anchor.append(el)
        if el.tag == qn('wp:extent'):
            anchor.append(parse_xml('<wp:effectExtent %s l="0" t="0" r="0" b="0"/>' % nsdecls('wp')))
            anchor.append(parse_xml('<wp:wrapNone %s/>' % nsdecls('wp')))
    inline.getparent().replace(inline, anchor)
    out = BytesIO()
    d.save(out)
    return out.getvalue()


def register_letterhead_routes(app):
    @app.route('/letterhead_blank', methods=['POST'])
    def api_letterhead_blank():
        try:
            from app import _check_key
            err = _check_key()
            if err:
                return err
            data = request.get_json() or {}
            pdf = blank_pdf(data.get('entityKey'))
            if not pdf:
                return jsonify({'success': False, 'message': 'บริษัทนี้ยังไม่มีไฟล์หัวกระดาษของตัวเองในระบบ'})
            out = blank_docx(pdf) if data.get('format') == 'docx' else pdf
            return jsonify({'success': True, 'fileBase64': base64.b64encode(out).decode('utf-8')})
        except Exception as e:
            logger.error('letterhead_blank error: %s', e)
            from app import _safe_error
            return jsonify(_safe_error(e, 'letterhead_blank')), 500

    @app.route('/letterhead_overlay', methods=['POST'])
    def api_letterhead_overlay():
        try:
            from app import _check_key
            err = _check_key()
            if err:
                return err
            data = request.get_json() or {}
            try:
                raw = base64.b64decode(str(data.get('pdfBase64') or ''), validate=True)
            except (binascii.Error, ValueError):
                raw = b''
            if not raw.startswith(b'%PDF') or len(raw) > _MAX_BYTES:
                return jsonify({'success': False, 'message': 'ไม่ใช่ไฟล์ PDF หรือใหญ่เกินไป'}), 400
            out = merge_on_template(strip_page_background(raw), str(data.get('entityKey') or ''))
            return jsonify({'success': True, 'pdfBase64': base64.b64encode(out).decode('utf-8'),
                            'pages': len(PdfReader(BytesIO(out)).pages)})
        except Exception as e:
            logger.error('letterhead_overlay error: %s', e)
            from app import _safe_error
            return jsonify(_safe_error(e, 'letterhead_overlay')), 500
