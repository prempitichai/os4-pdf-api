#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_lg_pettycash.py — Landscape A4
1. Request Approve LG — auto-expand ไม่จำกัดรายการ
2. Petty Cash
ทั้งคู่เป็น Landscape A4 — พื้นที่กว้างพอสำหรับข้อมูลภาษาไทยยาวๆ

★ v4 — แก้ไข:
  1. Font registration guard — ใช้ try/except ตรวจสอบก่อน register
  2. เพิ่ม raise FileNotFoundError เมื่อหาฟอนต์ไม่พบ (แทน silent fail)
  3. Validate items type ก่อนใช้งาน
  4. Font size +2pt ทุกจุด (กลับค่าจาก v3 ที่ลดไป -2pt)
"""

import io
import logging
import os
from datetime import datetime

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from doc_texts import L
from template_utils import th_pt, wrap_text, company_name

logger = logging.getLogger(__name__)

# ── FONT PATH ────────────────────────────────────────────────────────────────
_FONT_SEARCH = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'),
    '/app/fonts',
    os.path.expanduser('~/fonts'),
]

def _find_font(fn):
    """ค้นหาไฟล์ฟอนต์จากหลาย path"""
    for d in _FONT_SEARCH:
        p = os.path.join(d, fn)
        if os.path.isfile(p):
            return p
    return None


# ★ แก้ไข #1: guard ป้องกัน register ซ้ำ + raise เมื่อหาไม่พบ
_FONT_REG = False

def _register_fonts():
    """
    ลงทะเบียนฟอนต์ TH Sarabun New
    - ตรวจสอบ _FONT_REG flag ป้องกัน register ซ้ำ
    - ใช้ pdfmetrics.getFont() ตรวจสอบซ้ำก่อน register จริง
    - ★ แก้ไข #2: raise FileNotFoundError เมื่อหาฟอนต์ไม่พบ
    """
    global _FONT_REG
    if _FONT_REG:
        return

    font_pairs = [
        ('THSarabunNew',      'THSarabunNew.ttf'),
        ('THSarabunNew-Bold', 'THSarabunNew-Bold.ttf'),
    ]
    for name, fn in font_pairs:
        try:
            pdfmetrics.getFont(name)
            logger.debug(f"ฟอนต์ '{name}' ถูก register แล้ว — ข้าม")
        except KeyError:
            p = _find_font(fn)
            if not p:
                # ★ แก้ไข: raise แทนที่จะ silent fail
                raise FileNotFoundError(
                    f"ไม่พบฟอนต์ '{fn}' — ค้นหาใน: {_FONT_SEARCH}\n"
                    f"กรุณาวาง font files ไว้ใน ./fonts/ หรือ /app/fonts/"
                )
            pdfmetrics.registerFont(TTFont(name, p))
            logger.info(f"ลงทะเบียนฟอนต์: {name} จาก {p}")

    _FONT_REG = True


# ── ข้อมูลบริษัทของหัวฟอร์ม ─────────────────────────────────────────────────────
def _co(data, key):
    """ข้อมูลบริษัทของหัวฟอร์ม — web app ส่งมาใน payload (หน้า Admin → แท็บ "บริษัท" ของ CONTRACT Tracker)
    ไม่ได้ส่งมา: ชื่อ / ชื่ออังกฤษ ใช้ชื่อสำรองตามรหัสบริษัท (data['entity']) ; ช่องอื่น → '-'
    (บริการนี้ไม่เก็บที่อยู่ / เบอร์โทร / เลขผู้เสียภาษีของบริษัทเอง — ดู template_utils.GROUP_COMPANIES)
    entity = 'none' = ชื่อบริษัทที่ผู้ใช้พิมพ์เองในฟอร์ม → ไม่ใช้ชื่อสำรอง"""
    v = data.get(key)
    if v and str(v).strip():
        return str(v).strip()
    ent = str(data.get('entity') or '').strip().lower()
    if ent != 'none':
        if key == 'companyName':
            return company_name(ent)
        if key == 'companyNameEn':
            return company_name(ent, english=True)
    return '-'

# ── PAGE (Landscape A4) ───────────────────────────────────────────────────────
L_W, L_H = landscape(A4)    # 841.89 x 595.28 pt
ML = 20 * mm; MR = 20 * mm; MT = 15 * mm; MB = 14 * mm
CW = L_W - ML - MR          # ~525 pt content width

# ── COLORS ───────────────────────────────────────────────────────────────────
CP   = HexColor('#1a237e');  CA   = HexColor('#1e40af')
CH   = HexColor('#333333');  CT   = HexColor('#222222')
CM   = HexColor('#666666');  CL   = HexColor('#999999')
CBG  = HexColor('#f8f9fa');  CBG2 = HexColor('#e8eaf6')
CB   = HexColor('#cccccc');  CB2  = HexColor('#e2e8f0')
CR   = HexColor('#c62828');  CG   = HexColor('#0d9488')
CRA  = HexColor('#f5f5ff')

# ★ เปลี่ยนจาก FreeSerif → THSarabunNew
F  = 'THSarabunNew'
FB = 'THSarabunNew-Bold'

# ── ขนาดตัวอักษร — TH Sarabun New 14 แบบ Word ทั้งฟอร์ม (กำหนดผ่าน th_pt ดู template_utils) ──
# เดิมแต่ละจุดใช้ 7–14 (= 10.7–21.4 ใน Word)
S16 = th_pt(16)   # ชื่อบริษัท / ชื่อฟอร์ม / ยอดรวม
S14 = th_pt(14)   # ข้อความทั้งหมด
S12 = th_pt(12)   # ที่อยู่บริษัทใต้ชื่อ (ส่วนหัวฟอร์ม)
S8  = th_pt(8)    # ข้อความขอบกระดาษ: เลขหน้า, ข้อความท้ายกระดาษ
LINE = 15         # ระยะบรรทัดของข้อความในตาราง (pt)


# ── HELPERS ───────────────────────────────────────────────────────────────────

def _fm(v):
    """Format ตัวเลขเป็น comma-separated พร้อม 2 ทศนิยม, คืน '-' ถ้าเป็น 0"""
    try:
        n = float(str(v or '0').replace(',', ''))
        return '-' if n == 0 else f"{n:,.2f}"
    except (ValueError, TypeError):
        return '-'

def _fmb(v):
    """Format ตัวเลข คืน '' ถ้าเป็น 0 (สำหรับ cell ว่าง)"""
    try:
        n = float(str(v or '0').replace(',', ''))
        return '' if n == 0 else f"{n:,.2f}"
    except (ValueError, TypeError):
        return ''

def _pf(v):
    """Parse float อย่างปลอดภัย"""
    try:
        return float(str(v or '0').replace(',', ''))
    except (ValueError, TypeError):
        return 0.0

def _s(v, d='-'):
    """Safe string — คืน default ถ้าว่าง"""
    s = str(v or '').strip()
    return s if s else d

def _tbe():
    """วันที่ปัจจุบันในรูปแบบ พ.ศ."""
    n = datetime.now()
    return f"{n.day:02d}/{n.month:02d}/{n.year + 543}"

def _th(cv, x, y, text, f, s, c, a, w):
    """หัวคอลัมน์ — ผู้ใช้แก้ให้ยาวกว่าช่อง → ย่อตัวอักษรให้พอดี (w = ความกว้างช่อง)"""
    _tx(cv, x, y, text, f, min(s, s * (w - 3) / max(cv.stringWidth(text, f, s), 1)), c, a)


def _tx(c, x, y, t, f=F, s=None, co=CT, a='left'):
    """วาดข้อความ — ขนาดเริ่มต้น = S14 (TH Sarabun New 14 แบบ Word)"""
    s = S14 if s is None else s
    c.setFont(f, s)
    c.setFillColor(co)
    if a == 'center':
        c.drawCentredString(x, y, t)
    elif a == 'right':
        c.drawRightString(x, y, t)
    else:
        c.drawString(x, y, t)

def _ln(c, x1, y1, x2, y2, co=CB, w=0.5, d=None):
    """วาดเส้น"""
    c.setStrokeColor(co); c.setLineWidth(w)
    if d:
        c.setDash(d[0], d[1])
    else:
        c.setDash([], 0)
    c.line(x1, y1, x2, y2)
    c.setDash([], 0)

def _rc(c, x, y, w, h, fi=None, st=CB, sw=0.5, r=0):
    """วาด rectangle"""
    c.setStrokeColor(st); c.setLineWidth(sw)
    if fi:
        c.setFillColor(fi)
        if r > 0: c.roundRect(x, y, w, h, r, fill=1, stroke=1)
        else:      c.rect(x, y, w, h, fill=1, stroke=1)
    else:
        if r > 0: c.roundRect(x, y, w, h, r, fill=0, stroke=1)
        else:      c.rect(x, y, w, h, fill=0, stroke=1)

def _trunc(cv, t, fo, sz, mw):
    """ตัดข้อความตาม pixel width จริง พร้อม ellipsis"""
    if not t:
        return t
    t = str(t)
    if cv.stringWidth(t, fo, sz) <= mw:
        return t
    while len(t) > 1 and cv.stringWidth(t + '…', fo, sz) > mw:
        t = t[:-1]
    return t + '…'

def _wrap(cv, t, fo, sz, mw, ml=2):
    """แบ่งข้อความเป็นหลายบรรทัด — สูงสุด ml บรรทัด (บรรทัดสุดท้ายมี '…' ถ้าข้อความยังเหลือ)
    ตัดที่ช่องว่างก่อน และไม่แยกสระ/วรรณยุกต์ออกจากพยัญชนะ (template_utils.wrap_text)"""
    return wrap_text(lambda x: cv.stringWidth(x, fo, sz), t, mw, ml)


def _tick(cv, x, y, sz, co=CH):
    """เครื่องหมายถูกในช่องสี่เหลี่ยม (วาดเป็นเส้น — ฟอนต์ไม่มีอักขระ ✓ เดิมจึงพิมพ์ออกมาเป็นกล่องเปล่า)"""
    cv.setStrokeColor(co); cv.setLineWidth(1.3)
    cv.line(x + sz * 0.18, y + sz * 0.50, x + sz * 0.40, y + sz * 0.24)
    cv.line(x + sz * 0.40, y + sz * 0.24, x + sz * 0.84, y + sz * 0.78)
    cv.setLineWidth(0.5)


def _safe_items(data):
    """
    ★ แก้ไข #3: Validate items type
    ป้องกัน crash เมื่อ client ส่ง items เป็น string, dict หรือ None
    """
    items = data.get('items')
    if not isinstance(items, list):
        if items is not None:
            logger.warning(f"'items' ควรเป็น list แต่ได้รับ {type(items).__name__} — ใช้ list ว่าง")
        return [{}]
    return items if items else [{}]


# ════════════════════════════════════════════════════════════
# 1. REQUEST APPROVE LG — Landscape A4
# ════════════════════════════════════════════════════════════

_BOTTOM = MB + 18      # เนื้อหาต้องอยู่เหนือเส้นท้ายกระดาษ


def _company_header(cv, data, y, color):
    """ชื่อบริษัท + ที่อยู่ กลางหน้า — คืน y ใต้บรรทัดสุดท้าย"""
    pw = L_W
    _tx(cv, pw/2, y, _co(data, 'companyName'), FB, S16, color, 'center'); y -= 14
    en = _co(data, 'companyNameEn')
    if en != '-':
        _tx(cv, pw/2, y, L('{ชื่ออังกฤษ} (สำนักงานใหญ่)', {'ชื่ออังกฤษ': en}), F, S12, CM, 'center'); y -= 10
    adr = _co(data, 'address')
    if adr != '-':
        _tx(cv, pw/2, y, adr, F, S12, CL, 'center'); y -= 10
    # ช่องที่ไม่มีข้อมูล (เช่น แฟกซ์) ไม่พิมพ์ — เดิมพิมพ์ "แฟกซ์: -"
    inf = '  '.join(x for x in (
        L('โทร. {โทรศัพท์}', {'โทรศัพท์': _co(data, 'phone')}) if _co(data, 'phone') != '-' else '',
        L('แฟกซ์: {แฟกซ์}', {'แฟกซ์': _co(data, 'fax')}) if _co(data, 'fax') != '-' else '',
        L('เลขประจำตัวผู้เสียภาษี: {เลขผู้เสียภาษี}', {'เลขผู้เสียภาษี': _co(data, 'taxId')}) if _co(data, 'taxId') != '-' else '') if x)
    _tx(cv, pw/2, y, inf, F, S12, CL, 'center')
    return y


def generate_lg_pdf(data):
    """
    สร้าง PDF ขออนุมัติหนังสือค้ำประกัน (Request Approve LG)
    ขึ้นหน้าใหม่เองเมื่อรายการไม่พอหน้า — ส่วนสรุป/ลงนามอยู่หน้าเดียวกับรายการสุดท้ายเสมอ
    """
    _register_fonts()
    items = _safe_items(data)
    # รอบแรกวาดบน canvas ทิ้งเพื่อนับจำนวนหน้า (ใช้พิมพ์ "หน้า x/y")
    tp = _lg_draw(canvas.Canvas(io.BytesIO(), pagesize=landscape(A4)), data, items, 0)
    buf = io.BytesIO()
    cv  = canvas.Canvas(buf, pagesize=landscape(A4))
    _lg_draw(cv, data, items, tp)
    cv.save(); buf.seek(0)
    return buf.getvalue()


def _lg_draw(cv, data, items, tp):
    """วาดฟอร์ม LG ทั้งฉบับ — คืนจำนวนหน้า (tp = จำนวนหน้าทั้งหมดถ้าทราบแล้ว)"""
    pw, ph = L_W, L_H
    tx = ML
    sw = lambda t, f=F, z=S14: cv.stringWidth(t, f, z)

    tot_amt = sum(_pf(it.get('amount')) for it in items)
    tot_fee = sum(_pf(it.get('fee'))    for it in items)

    # Column widths — No. | SR No. | เลขสัญญา | ชื่อโครงการ / คู่สัญญา | สถานะ | เริ่มต้น | สิ้นสุด | เดือน | วงเงิน BG | ค่าธรรมเนียม
    col_raw = [22, 70, 70, 188, 42, 58, 58, 32, 78, 77]
    sc  = CW / sum(col_raw)
    cw  = [w * sc for w in col_raw]

    row_h = 36; hdr_h = 22

    note = _s(data.get('note', ''), '')
    note_lines = _wrap(cv, note, F, S14, CW - 10, 3) if note and note != '-' else []
    # ความสูงของส่วนปิดท้าย: แถวรวม + กล่อง Total Fee + หมายเหตุ + ลงนาม
    closing_h = (20 + 8) + (24 + 10) + ((LINE * (1 + len(note_lines)) + 6) if note_lines else 0) + (8 + 62)

    st = {'page': 1, 'y': 0, 'rows': 0}

    def footer():
        _ln(cv, ML, MB+10, pw-MR, MB+10, CB2, 0.3)
        _tx(cv, pw/2, MB+2,
            f"{L('Request Approve LG — Contract Tracker Pro')}  |  Generated: {_tbe()}  |  หน้า {st['page']}/{tp or st['page']}",
            F, S8, CL, 'center')

    def table_header(y):
        _rc(cv, tx, y - hdr_h, CW, hdr_h, fi=HexColor('#eeeeee'), st=CB, sw=0.5)
        hds = ['No.', 'SR No.', 'เลขสัญญา', 'ชื่อโครงการ / คู่สัญญา',
               'สถานะ', 'เริ่มต้น', 'สิ้นสุด', 'เดือน', 'วงเงิน BG', 'ค่าธรรมเนียม']
        hal = ['center', 'left', 'left', 'left', 'center', 'left', 'left', 'center', 'right', 'right']
        cx = tx
        for hd, ha, w in zip(hds, hal, cw):
            hx = (cx + w/2 if ha == 'center' else
                  cx + 3   if ha == 'left'   else
                  cx + w - 3)
            _th(cv, hx, y - hdr_h + 7, L(hd), FB, S14, CH, ha, w)
            cx += w
        cx = tx
        for w in cw:
            cx += w
            if cx < tx + CW - 1:
                _ln(cv, cx, y, cx, y - hdr_h, CB, 0.3)
        return y - hdr_h

    def new_page():
        footer()
        cv.showPage()
        cv.setPageSize(landscape(A4))
        st['page'] += 1; st['rows'] = 0
        y = ph - MT
        _tx(cv, ML, y, L('Request Approve LG (ต่อ)'), FB, S14, CH)
        _tx(cv, pw-MR, y, f"หน้า {st['page']}/{tp or st['page']}", F, S8, CL, 'right')
        y -= 6
        _ln(cv, ML, y, pw-MR, y, CB, 0.5); y -= 14
        st['y'] = table_header(y)

    # ── หน้าแรก: หัวบริษัท + ชื่อฟอร์ม + ข้อมูลสรุป ──
    cv.setPageSize(landscape(A4))
    y = _company_header(cv, data, ph - MT, CH) - 14
    _ln(cv, ML, y, pw-MR, y, CH, 1.2); y -= 16
    _tx(cv, pw/2, y, L('Request Approve LG (ขออนุมัติหนังสือค้ำประกัน)'), FB, S16, CH, 'center'); y -= 9
    _ln(cv, ML, y, pw-MR, y, CH, 1.2); y -= 17

    c1 = ML; c2 = pw/2 + 10
    w1 = max(sw(L('Date :'), FB), sw(L('จำนวนรายการ :'), FB)) + 8          # ค่าเริ่มหลังป้ายที่ยาวที่สุด (เดิมป้ายทับค่า)
    w2 = max(sw(L('Create LG By :'), FB), sw(L('รวมวงเงินทั้งหมด :'), FB)) + 8
    _tx(cv, c1, y, L('Date :'), FB, S14, CM)
    _tx(cv, c1 + w1, y, _s(data.get('date', _tbe())), F, S14, CT)
    _tx(cv, c2, y, L('Create LG By :'), FB, S14, CM)
    _tx(cv, c2 + w2, y, _s(data.get('createdBy'), ''), F, S14, CT); y -= LINE
    _tx(cv, c1, y, L('จำนวนรายการ :'), FB, S14, CM)
    _tx(cv, c1 + w1, y, L('{จำนวน} รายการ', {'จำนวน': len(items)}), F, S14, CT)
    _tx(cv, c2, y, L('รวมวงเงินทั้งหมด :'), FB, S14, CM)
    _tx(cv, c2 + w2, y, L('{ยอดเงิน} บาท', {'ยอดเงิน': _fm(tot_amt)}), FB, S14, CA); y -= 12
    st['y'] = table_header(y)

    # ── DATA ROWS ──
    for ai, item in enumerate(items):
        is_last_item = ai == len(items) - 1
        need = row_h + (closing_h if is_last_item else 0)
        if st['y'] - need < _BOTTOM and st['rows'] > 0:
            new_page()
        y  = st['y']
        ry = y - row_h
        bg = CRA if st['rows'] % 2 == 1 else None
        _rc(cv, tx, ry, CW, row_h, fi=bg, st=CB2, sw=0.3)
        cx = tx
        for w in cw:
            cx += w
            if cx < tx + CW - 1:
                _ln(cv, cx, y, cx, ry, CB2, 0.3)

        cx = tx; ty1 = ry + row_h - 12; ty2 = ty1 - LINE

        _tx(cv, cx + cw[0]/2, ty1, str(ai+1), F, S14, CT, 'center'); cx += cw[0]
        _tx(cv, cx + 3, ty1, _trunc(cv, _s(item.get('sr'),       '-'), F, S14, cw[1]-6), F, S14, CT); cx += cw[1]
        _tx(cv, cx + 3, ty1, _trunc(cv, _s(item.get('contract'), '-'), F, S14, cw[2]-6), F, S14, CT); cx += cw[2]

        # ชื่อโครงการ (wrap 2 lines) + คู่สัญญา
        proj_lines = _wrap(cv, _s(item.get('project'), '-'), FB, S14, cw[3] - 6, 2)
        _tx(cv, cx + 3, ty1, proj_lines[0], FB, S14, CT)
        if len(proj_lines) > 1:
            _tx(cv, cx + 3, ty2, proj_lines[1], FB, S14, CT)
        else:
            cust = _s(item.get('customer'), '')
            if cust and cust != '-':
                _tx(cv, cx + 3, ty2, _trunc(cv, cust, F, S14, cw[3]-6), F, S14, CM)
        cx += cw[3]

        urg = item.get('urgent') in [True, 'TRUE', 'true', '1']
        if urg:
            _rc(cv, cx + (cw[4]-30)/2, ty1-3.5, 30, 13,
                fi=HexColor('#ffebee'), st=HexColor('#ef9a9a'), sw=0.3, r=2)
            _tx(cv, cx + cw[4]/2, ty1, L('ด่วน'), FB, S14, CR, 'center')
        else:
            _tx(cv, cx + cw[4]/2, ty1, L('ปกติ'), F,  S14, CM, 'center')
        cx += cw[4]

        _tx(cv, cx + 3, ty1, _s(item.get('start'), '-'), F, S14, CT); cx += cw[5]
        _tx(cv, cx + 3, ty1, _s(item.get('end'),   '-'), F, S14, CT); cx += cw[6]
        _tx(cv, cx + cw[7]/2, ty1, _s(item.get('duration'), '-'), F, S14, CT, 'center'); cx += cw[7]
        _tx(cv, cx + cw[8]-3, ty1, _fm(item.get('amount')), F, S14, CT, 'right'); cx += cw[8]
        _tx(cv, cx + cw[9]-3, ty1, _fm(item.get('fee')),    F, S14, CT, 'right')

        st['y'] = ry; st['rows'] += 1

    # ── Total row ──
    y = st['y']
    th = 20; ty = y - th
    _rc(cv, tx, ty, CW, th, fi=CBG2, st=CB, sw=0.5)
    _tx(cv, tx + sum(cw[:8]) - 5,  ty + 6, L('รวมทั้งหมด'),  FB, S14, CH, 'right')
    _tx(cv, tx + sum(cw[:9]) - 3,  ty + 6, _fm(tot_amt),  FB, S14, CH, 'right')
    _tx(cv, tx + sum(cw[:10]) - 3, ty + 6, _fm(tot_fee),  FB, S14, CH, 'right')
    y = ty - 8

    # ── Grand total box ──
    _rc(cv, ML + CW*0.5, y-24, CW*0.5, 24, fi=CBG2, st=CB2, sw=0.3, r=4)
    _tx(cv, pw-MR-8, y-16, L('Total Fee : {ค่าธรรมเนียมรวม} บาท', {'ค่าธรรมเนียมรวม': _fm(tot_fee)}), FB, S16, CP, 'right')
    y -= 34

    # ── หมายเหตุ ──
    if note_lines:
        y -= 4
        _tx(cv, ML, y, L('หมายเหตุ :'), FB, S14, CM); y -= LINE
        for ln in note_lines:
            _tx(cv, ML + 5, y, ln, F, S14, CT); y -= LINE
        y -= 2

    # ── Signature ──
    y -= 8; sgw = CW / 2 - 15
    for sx, lbl in [(ML, 'ผู้ขอ (Requested By)'), (ML + sgw + 30, 'ผู้อนุมัติ (Approved By)')]:
        _tx(cv, sx, y, L(lbl), FB, S14, CM)
        _ln(cv, sx, y-30, sx+sgw-10, y-30, CB, 0.5, (2, 2))
        _tx(cv, sx, y-43, L('ลงชื่อ ...................................'), F, S14, CL)
        _tx(cv, sx, y-57, L('วันที่ ......../........./............'),    F, S14, CL)

    footer()
    return st['page']


# ════════════════════════════════════════════════════════════
# 2. PETTY CASH — Landscape A4
# ════════════════════════════════════════════════════════════

def generate_pettycash_pdf(data):
    """
    สร้าง PDF เอกสารขออนุมัติเบิกจ่ายเงินสดย่อย (Petty Cash) — Landscape A4
    ขึ้นหน้าใหม่เองเมื่อรายการไม่พอหน้า (เดิมวาดต่อลงไปจนล้นกระดาษ)
    """
    _register_fonts()
    items = data.get('items', [])
    if not isinstance(items, list):
        logger.warning(f"petty cash 'items' ได้รับ {type(items).__name__} — ใช้ list ว่าง")
        items = []
    items = [it if isinstance(it, dict) else {} for it in items]
    tp = _pc_draw(canvas.Canvas(io.BytesIO(), pagesize=landscape(A4)), data, items, 0)
    buf = io.BytesIO()
    cv  = canvas.Canvas(buf, pagesize=landscape(A4))
    _pc_draw(cv, data, items, tp)
    cv.save(); buf.seek(0)
    return buf.getvalue()


def _pc_draw(cv, data, items, tp):
    """วาดฟอร์ม Petty Cash ทั้งฉบับ — คืนจำนวนหน้า"""
    pw, ph = L_W, L_H
    tx = ML
    sw = lambda t, f=F, z=S14: cv.stringWidth(t, f, z)

    payee      = _s(data.get('payee'), '')
    pay_method = data.get('payMethod', 'cash')
    pay_date   = _s(data.get('payDate', _tbe()))
    doc_ref    = _s(data.get('docRef'), '')

    wht_rate   = _s(data.get('whtRate'), '')        # อัตราหักเมื่อทุกรายการหักอัตราเดียวกัน (GAS คำนวณ) ; ว่าง = ไม่พิมพ์ %
    net_text   = _s(data.get('netText'), '')        # จำนวนเงินสุทธิเป็นตัวอักษร (GAS: _bahtText_)

    ta = sum(_pf(it.get('amount')) for it in items)
    tv = sum(_pf(it.get('vat'))    for it in items)
    tw = sum(_pf(it.get('wht'))    for it in items)
    tn = sum(_pf(it.get('net'))    for it in items)

    # ลำดับ | รหัสงาน | รายการ | เลขที่เอกสาร | รายจ่ายก่อนหักภาษี | ภาษีซื้อ | ภาษีหัก ณ ที่จ่าย | จำนวนเงินสุทธิ
    # เลขที่เอกสาร / รหัสงานกว้างขึ้น (เดิม 78 / 56 ถูกตัด '…') — คอลัมน์รายการแคบลง ความกว้างรวมเท่าเดิม
    pc_raw = [32, 60, 206, 104, 78, 60, 72, 78]
    pc_sc  = CW / sum(pc_raw)
    pcw    = [w * pc_sc for w in pc_raw]
    row_h = 24; hdr_h = 32
    SIG_H = 58
    closing_h = (22 + 10) + 34 + SIG_H * 2 + (16 if net_text else 0)

    st = {'page': 1, 'y': 0, 'rows': 0}

    def footer():
        _ln(cv, ML, MB+10, pw-MR, MB+10, CB2, 0.3)
        pg = f"  |  หน้า {st['page']}/{tp or st['page']}" if (tp or st['page']) > 1 else ''
        _tx(cv, pw/2, MB+2,
            f"{L('เอกสารขออนุมัติเบิกจ่ายเงินสดย่อย (Petty Cash) — Contract Tracker Pro')}  |  Generated: {_tbe()}{pg}",
            F, S8, CL, 'center')

    def table_header(y):
        _rc(cv, tx, y-hdr_h, CW, hdr_h, fi=CP, st=CP, sw=0.5)
        hds = [L(t, {'อัตรา': wht_rate}) for t in (
            'ลำดับ', 'รหัสงาน', 'รายการ', 'เลขที่เอกสาร', 'รายจ่ายก่อน\nหักภาษี', 'ภาษีซื้อ',
            'ภาษีหัก ณ\nที่จ่าย' + (' ({อัตรา}%)' if wht_rate else ''), 'จำนวนเงิน\nสุทธิ')]
        cx = tx
        for ht, w in zip(hds, pcw):
            ht = ht.split('\n')
            if len(ht) > 1:
                _th(cv, cx + w/2, y - 12,        ht[0], FB, S14, white, 'center', w)
                _th(cv, cx + w/2, y - hdr_h + 6, ' '.join(ht[1:]), FB, S14, white, 'center', w)
            else:
                _th(cv, cx + w/2, y - hdr_h + 12, ht[0], FB, S14, white, 'center', w)
            cx += w
        return y - hdr_h

    def new_page():
        footer()
        cv.showPage()
        cv.setPageSize(landscape(A4))
        st['page'] += 1; st['rows'] = 0
        y = ph - MT
        _tx(cv, ML, y, L('เอกสารขออนุมัติเบิกจ่าย เงินสดย่อย ( Petty Cash ) (ต่อ)'), FB, S14, CP)
        _tx(cv, pw-MR, y, f"หน้า {st['page']}/{tp or st['page']}", F, S8, CL, 'right')
        y -= 6
        _ln(cv, ML, y, pw-MR, y, CB, 0.5); y -= 14
        st['y'] = table_header(y)

    def draw_row(item, rh, desc_lines, job_lines=None, doc_lines=None):
        y = st['y']; ry = y - rh
        bg = CRA if st['rows'] % 2 == 1 else None
        _rc(cv, tx, ry, CW, rh, fi=bg, st=CB2, sw=0.3)
        cx = tx
        for w in pcw:
            cx += w
            if cx < tx + CW - 1:
                _ln(cv, cx, y, cx, ry, CB2, 0.3)
        if item:
            cx  = tx; tty = y - 15
            _tx(cv, cx + pcw[0]/2, tty, str(item.get('seq') or st['count'] + 1), F, S14, CT, 'center'); cx += pcw[0]
            for li, ln in enumerate(job_lines or ['']):
                _tx(cv, cx + 3, tty - li * LINE, ln, F, S14, CT)
            cx += pcw[1]
            for li, ln in enumerate(desc_lines):
                _tx(cv, cx + 3, tty - li * LINE, ln, F, S14, CT)
            cx += pcw[2]
            for li, ln in enumerate(doc_lines or ['']):
                _tx(cv, cx + 3, tty - li * LINE, ln, F, S14, CT)
            cx += pcw[3]
            _tx(cv, cx + pcw[4]-3, tty, _fmb(item.get('amount')), F, S14, CT, 'right'); cx += pcw[4]
            _tx(cv, cx + pcw[5]-3, tty, _fmb(item.get('vat')),    F, S14, CT, 'right'); cx += pcw[5]
            _tx(cv, cx + pcw[6]-3, tty, _fmb(item.get('wht')),    F, S14, CT, 'right'); cx += pcw[6]
            _tx(cv, cx + pcw[7]-3, tty, _fmb(item.get('net')),    F, S14, CT, 'right')
        st['y'] = ry; st['rows'] += 1

    # ── HEADER ──
    cv.setPageSize(landscape(A4))
    y = ph - MT
    _ln(cv, ML, y+2, pw-MR, y+2, CP, 2)
    y = _company_header(cv, data, y - 11, CP) - 9
    _ln(cv, ML, y, pw-MR, y, CP, 1.5); y -= 18

    # ── TITLE ──
    _rc(cv, ML, y-18, CW, 18, fi=CBG, st=CB2, sw=0.3, r=3)
    _tx(cv, pw/2, y-13, L('เอกสารขออนุมัติเบิกจ่าย เงินสดย่อย ( Petty Cash )'), FB, S16, CP, 'center')
    y -= 30

    # ── INFO SECTION ──
    lbl = L('จ่ายให้ บมจ./บจก./หจก./หสม./บุคคลธรรมดา')
    _tx(cv, ML, y, lbl, FB, S14, CM)
    vx = ML + sw(lbl, FB) + 8
    _tx(cv, vx, y, _trunc(cv, payee if payee != '-' else '', F, S14, pw - MR - vx - 2), F, S14, CT)
    _ln(cv, vx - 2, y-3, pw-MR, y-3, CB, 0.5, (1, 2)); y -= 17

    _tx(cv, ML, y, L('ชำระโดย'), FB, S14, CM)
    cbx = ML + sw(L('ชำระโดย'), FB) + 8
    _rc(cv, cbx, y-2, 10, 10, st=CH, sw=0.5)
    if pay_method == 'cheque':
        _tick(cv, cbx, y-2, 10, CP)
    _tx(cv, cbx+14, y, L('เช็ค'), F, S14, CT)

    cbx2 = cbx + 14 + sw(L('เช็ค')) + 14
    _rc(cv, cbx2, y-2, 10, 10, st=CH, sw=0.5)
    if pay_method == 'cash':
        _tick(cv, cbx2, y-2, 10, CP)
    _tx(cv, cbx2+14, y, L('เงินสด'), F, S14, CT)

    dlx = cbx2 + 14 + sw(L('เงินสด')) + 24
    _tx(cv, dlx, y, L('ลงวันที่'), FB, S14, CM)
    dvx = dlx + sw(L('ลงวันที่'), FB) + 8
    _tx(cv, dvx, y, pay_date, F, S14, CT)
    _ln(cv, dvx - 2, y-3, dvx + 90, y-3, CB, 0.5, (1, 2))
    rlx = dvx + 104
    _tx(cv, rlx, y, L('เลขที่'), FB, S14, CM)
    rvx = rlx + sw(L('เลขที่'), FB) + 8
    _tx(cv, rvx, y, _trunc(cv, doc_ref if doc_ref != '-' else '', F, S14, pw - MR - rvx - 2), F, S14, CT)
    _ln(cv, rvx - 2, y-3, pw-MR, y-3, CB, 0.5, (1, 2))
    y -= 17

    # ── สัญญาอ้างอิง ──
    cn = _s(data.get('contractName'), '')
    ci = _s(data.get('contractId'),   '')
    if cn and cn != '-':
        _tx(cv, ML, y, L('สัญญา :'), FB, S14, CM)
        cvx = ML + sw(L('สัญญา :'), FB) + 8
        idx = pw/2 + 60
        _tx(cv, cvx, y, _trunc(cv, cn, F, S14, idx - cvx - 14), F, S14, CT)
        _tx(cv, idx, y, L('เลขที่สัญญา :'), FB, S14, CM)
        ivx = idx + sw(L('เลขที่สัญญา :'), FB) + 8
        _tx(cv, ivx, y, _trunc(cv, ci if ci != '-' else '', F, S14, pw - MR - ivx - 2), F, S14, CT)
        y -= 16
    y -= 2

    # ── TABLE ──
    st['y'] = table_header(y)
    st['count'] = 0
    for ri, item in enumerate(items):
        desc = _s(item.get('description'), '') if item.get('description') else ''
        desc_lines = _wrap(cv, desc, F, S14, pcw[2] - 6, 3) if desc else ['']
        job = _s(item.get('jobCode'), '')
        doc = _s(item.get('docNo'), '')
        job_lines  = _wrap(cv, job, F, S14, pcw[1] - 6, 2) if job else ['']
        doc_lines  = _wrap(cv, doc, F, S14, pcw[3] - 6, 2) if doc else ['']
        rh = max(row_h, 9 + max(len(desc_lines), len(job_lines), len(doc_lines)) * LINE)
        is_last_item = ri == len(items) - 1
        need = rh + (closing_h if is_last_item else 0)
        if st['y'] - need < _BOTTOM and st['rows'] > 0:
            new_page()
        draw_row(item or {'seq': ri + 1}, rh, desc_lines, job_lines, doc_lines)
        st['count'] += 1

    # แถวว่างให้เขียนเพิ่ม (รวมแล้วไม่เกิน 6 แถว) — เฉพาะเท่าที่หน้านี้ยังมีที่พอสำหรับส่วนปิดท้าย
    while st['count'] < 6 and st['y'] - row_h - closing_h >= _BOTTOM:
        draw_row(None, row_h, [''])
        st['count'] += 1

    # ── TOTAL ROW ──
    y = st['y']
    tth = 22; tty = y - tth
    _rc(cv, tx, tty, CW, tth, fi=CBG2, st=CB, sw=0.5)
    _tx(cv, tx + sum(pcw[:4])/2, tty+7, L('รวมทั้งหมด'),          FB, S14, CP, 'center')
    _tx(cv, tx + sum(pcw[:5])-3, tty+7, _fm(ta) if ta else '', FB, S14, CP, 'right')
    _tx(cv, tx + sum(pcw[:6])-3, tty+7, _fm(tv) if tv else '', FB, S14, CP, 'right')
    _tx(cv, tx + sum(pcw[:7])-3, tty+7, _fm(tw) if tw else '', FB, S14, CP, 'right')
    _tx(cv, tx + sum(pcw[:8])-3, tty+7, _fm(tn) if tn else '', FB, S14, CG, 'right')
    y = tty - 10

    # ── Grand total box ──
    _rc(cv, ML + CW*0.45, y-24, CW*0.55, 24, fi=CBG2, st=CB2, sw=0.3, r=4)
    _tx(cv, pw-MR-8, y-16,
        L('จำนวนเงินสุทธิ : {ยอดสุทธิ} บาท', {'ยอดสุทธิ': _fm(tn) if tn else '-'}),
        FB, S16, CG, 'right')
    if net_text:
        _tx(cv, pw-MR-8, y-38, f"({net_text})", F, S14, CG, 'right')
        y -= 16
    y -= 38

    # ── SIGNATURES (4 ช่อง 2x2) ──
    sgw = CW / 2 - 15
    sigs = [
        ('ผู้ขอเบิก',   data.get('requester', '')),
        ('ผู้รับเงิน',  data.get('receiver',  '')),
        ('ฝ่ายบัญชี',  data.get('accounting', '')),
        ('ผู้อนุมัติ',  data.get('approver',  '')),
    ]
    for si, (lbl, name) in enumerate(sigs):
        lbl = L(lbl)
        sx = ML if si % 2 == 0 else ML + sgw + 30
        sy = y  if si < 2      else y - SIG_H
        _tx(cv, sx, sy, lbl, FB, S14, CM)
        if name:
            _tx(cv, sx + sw(lbl, FB) + 10, sy, _s(name, ''), F, S14, CT)
        _ln(cv, sx, sy-27, sx+sgw-10, sy-27, CB, 0.5, (2, 2))
        _tx(cv, sx, sy-40, L('ลงชื่อ ...........................  วันที่ ......../........./............'), F, S14, CL)

    footer()
    return st['page']
