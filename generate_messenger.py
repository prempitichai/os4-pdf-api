#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_messenger.py — ใบสั่งงาน Messenger & Logistic
★ v17 — v16 + ปรับหน้าตาให้สวยงาม
  - entity section band (light blue background)
  - title accent underline
  - section separator lines
  - left accent bars สำหรับ section headers
  - signature area background
  พิกัดทุกจุดวัดจาก PDF ต้นแบบโดยตรง (y ของ ReportLab = PH - y_pdf)
  - title        y_pdf=778.6 → t=63
  - entity row1  y_pdf=716.9 → t=125
  - entity row2  y_pdf=688.9 → t=153
  - vehicle      y_pdf=653.9 → t=188
  - urgency      y_pdf=625.9 → t=216
  - วันดำเนิน    y_pdf=599.9 → t=242
  - messenger    y_pdf=563.9 → t=278
  - รายละเอียด  y_pdf=528.9 → t=313 (5 lines: 344,375,406,437,468)
  - นำกลับ       y_pdf=373.9 → t=468 (3 lines: 504,539,575)
  - สถานที่       y_pdf=266.9 → t=575 (3 lines: 603,631,658)
  - sig receiver y_pdf=155.9 → t=686
  - sig order1   y_pdf=127.9 → t=714
  - sig order2   y_pdf=99.9  → t=742
  - sig approver y_pdf=71.9  → t=770
"""
import io
import os
import re
import base64
import logging
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

from messenger_images import SCM_LOGO_B64, SCM_WATERMARK_B64
from template_utils import fade_png_b64


_MSG_WM = []
def _messenger_watermark():
    if not _MSG_WM:
        _MSG_WM.append(fade_png_b64(SCM_WATERMARK_B64, SCM_LOGO_B64))
    return _MSG_WM[0]
from doc_texts import L
from template_utils import th_pt, th_box, wrap_text

logger = logging.getLogger(__name__)

# ── FONT REGISTRATION ────────────────────────────────────────────────────────
_FONT_SEARCH_DIRS = [
    './fonts/',
    '/app/fonts/',
    os.path.expanduser('~/fonts/'),
    '/usr/share/fonts/truetype/freefont/',
    './',
]
_FONT_REG = False

def _register_fonts():
    global _FONT_REG
    if _FONT_REG:
        return
    try:
        pdfmetrics.getFont('S')
        pdfmetrics.getFont('SB')
        _FONT_REG = True
        return
    except KeyError:
        pass

    found = False
    for fp in _FONT_SEARCH_DIRS:
        reg_path  = os.path.join(fp, 'THSarabunNew.ttf')
        bold_path = os.path.join(fp, 'THSarabunNew-Bold.ttf')
        if os.path.isfile(reg_path):
            try:
                pdfmetrics.registerFont(TTFont('S',  reg_path))
                if os.path.isfile(bold_path):
                    pdfmetrics.registerFont(TTFont('SB', bold_path))
                else:
                    pdfmetrics.registerFont(TTFont('SB', reg_path))
                    logger.warning(f"ไม่พบ THSarabunNew-Bold.ttf — ใช้ regular แทน")
                logger.info(f"ลงทะเบียนฟอนต์ Messenger จาก: {fp}")
                found = True
                break
            except Exception as e:
                logger.warning(f"Register font ล้มเหลวจาก {fp}: {e}")

    if not found:
        raise FileNotFoundError(
            f"ไม่พบ THSarabunNew.ttf ใน: {_FONT_SEARCH_DIRS}\n"
            "กรุณาวาง font files ไว้ใน ./fonts/ หรือ /app/fonts/"
        )
    _FONT_REG = True


# ── CONSTANTS ────────────────────────────────────────────────────────────────
PW, PH = A4            # 595.276 x 841.890
F       = 'S'          # THSarabunNew regular
FB      = 'SB'         # THSarabunNew bold

# ขนาดตัวอักษร — TH Sarabun New 14 แบบ Word ทั้งฟอร์ม (กำหนดผ่าน th_pt ดู template_utils)
# เดิม: ป้าย 12 (= 18.4 ใน Word) ค่าที่กรอก 10 (= 15.3) ตาราง 9.5 (= 14.5) ชื่อฟอร์ม 16 (= 24.5)
FS_T   = th_pt(16)     # title
FS_LBL = th_pt(14)     # label
FS_DAT = th_pt(14)     # data value
FS_DOT = 15.3          # dots (เส้นประของช่องกรอก — ขนาดจุดเท่าเดิม)
BOX_DAT = th_box(14)   # ความสูงตัวอักษรโดยประมาณของข้อมูล — ใช้กำหนดแถบพื้นขาวหลังข้อความ
FS_FOOT = th_pt(8)     # footer (ข้อความขอบกระดาษ)
CHK_SZ = 11            # ขนาดช่องตัวเลือก

LX = 50                # left margin (x)
RX = PW - 50           # right margin (x)

C   = HexColor('#333333')   # text ทั่วไป
CF  = HexColor('#1a237e')   # ค่าที่กรอก (น้ำเงินเข้ม)
CB  = HexColor('#bbbbbb')   # dots
CL  = HexColor('#cccccc')   # footer

# Design colors
C_ACCENT  = HexColor('#1a237e')   # blue accent
C_BAND    = HexColor('#eef0ff')   # entity/sig band fill
C_BAND_SIG = HexColor('#f4f5ff')  # sig area fill
C_BAND_BDR = HexColor('#c8c8c8')  # band border
C_SEP     = HexColor('#e0e0e8')   # separator line


# ── HELPERS ──────────────────────────────────────────────────────────────────

def Y(t):
    """แปลง t (จากบนลงล่าง) → y coordinate ของ ReportLab (จากล่างขึ้นบน)"""
    return PH - t


def _s(v, d=''):
    s = str(v or '').strip()
    # newlines from textarea → separator
    s = s.replace('\r\n', ' / ').replace('\r', ' / ').replace('\n', ' / ')
    # box/checkbox Unicode chars the Thai font can't render
    for ch in ('☐', '☑', '☒', '□', '■', '▪', '▫'):
        s = s.replace(ch, ' / ')
    s = s.strip(' /')
    return s if s else d


def _tbe():
    n = datetime.now()
    return f"{n.day:02d}/{n.month:02d}/{n.year + 543}"


def _dots(cv, x1, yt, x2):
    """วาด dot line แนวนอน จาก x1 ถึง x2 ที่ตำแหน่ง Y(yt)"""
    if x1 >= x2 - 2:
        return
    cv.setFont(F, FS_DOT)
    cv.setFillColor(CB)
    dw  = cv.stringWidth('.', F, FS_DOT)
    n   = int((x2 - x1) / (dw * 1.15))   # 1.15 = เว้นระยะ dot มากขึ้น ดูโปร่งกว่า
    txt = '.' * n
    while cv.stringWidth(txt, F, FS_DOT) > (x2 - x1) and n > 0:
        n -= 1
        txt = '.' * n
    cv.drawString(x1, Y(yt), txt)


def _fdots(cv, yt):
    """full-width thin underline"""
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(LX, Y(yt) - 2, RX, Y(yt) - 2)
    cv.setLineWidth(1.0)


def _flines(cv, text, yt_list, first_line_x=None):
    lines = []
    if text:
        mw_first = RX - (first_line_x or LX) - 2
        mw_rest  = RX - LX - 2
        rem = str(text)

        if first_line_x and rem:
            fit = rem
            while len(fit) > 1 and cv.stringWidth(fit, F, FS_DAT) > mw_first:
                fit = fit[:-1]
            lines.append(fit)
            rem = rem[len(fit):]

        while rem and len(lines) < len(yt_list):
            fit = rem
            while len(fit) > 1 and cv.stringWidth(fit, F, FS_DAT) > mw_rest:
                fit = fit[:-1]
            lines.append(fit)
            rem = rem[len(fit):]

    for i, yt in enumerate(yt_list):
        cx = (first_line_x or LX) if i == 0 else LX
        _fdots(cv, yt)

        if i < len(lines) and lines[i]:
            tw = cv.stringWidth(lines[i], F, FS_DAT)
            cv.setFillColor(white)
            cv.rect(cx - 1, Y(yt) - 2, tw + 4, BOX_DAT + 3, fill=1, stroke=0)
            cv.setFont(F, FS_DAT)
            cv.setFillColor(CF)
            cv.drawString(cx, Y(yt) + 1, lines[i])


def _draw_checkmark(cv, x, ry, sz, color):
    cv.setStrokeColor(color)
    cv.setLineWidth(1.8)
    p1x = x + sz * 0.15;  p1y = ry + sz * 0.48
    p2x = x + sz * 0.38;  p2y = ry + sz * 0.22
    p3x = x + sz * 0.85;  p3y = ry + sz * 0.72
    cv.line(p1x, p1y, p2x, p2y)
    cv.line(p2x, p2y, p3x, p3y)
    cv.setLineWidth(1.0)


def _chk(cv, x, yt, checked, label):
    sz = CHK_SZ
    ry = Y(yt) - 2

    cv.setLineWidth(1.0)
    if checked:
        cv.setStrokeColor(HexColor('#4a5eb8'))
        cv.setFillColor(HexColor('#4a5eb8'))
        cv.roundRect(x, ry, sz, sz, 3, fill=1, stroke=1)
        _draw_checkmark(cv, x, ry, sz, white)
    else:
        cv.setStrokeColor(HexColor('#aab0c0'))
        cv.setFillColor(white)
        cv.roundRect(x, ry, sz, sz, 3, fill=1, stroke=1)

    cv.setFont(F, FS_LBL)
    cv.setFillColor(C)
    cv.drawString(x + sz + 5, ry + 2, label)


def _paren_chk(cv, x, yt, checked, label):
    """ตัวเลือกแบบ "( ☐ ) ข้อความ" ของส่วนยานพาหนะ / ความเร่งด่วน"""
    sz = CHK_SZ
    ry = Y(yt) - 2
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    cv.drawString(x, Y(yt), '(')
    bx = x + 7
    cv.setLineWidth(1.0)
    if checked:
        cv.setStrokeColor(HexColor('#4a5eb8')); cv.setFillColor(HexColor('#4a5eb8'))
        cv.roundRect(bx, ry, sz, sz, 3, fill=1, stroke=1)
        _draw_checkmark(cv, bx, ry, sz, white)
    else:
        cv.setStrokeColor(HexColor('#aab0c0')); cv.setFillColor(white)
        cv.roundRect(bx, ry, sz, sz, 3, fill=1, stroke=1)
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    cv.drawString(bx + sz + 4, Y(yt), ') ' + label)


def _fit(cv, val, max_w, lines=1, font=F):
    """ย่อตัวอักษร 14 → 9 จนข้อความพอดีช่อง คืน (ขนาด, [บรรทัด]) ; เล็กสุดแล้วยังเกิน → ท้ายบรรทัดสุดท้ายเป็น "…" (เดิมล้นขอบกระดาษ / ทับช่องข้าง ๆ)"""
    for pt in range(14, 8, -1):
        fs = th_pt(pt)
        out = wrap_text(lambda t: cv.stringWidth(t, font, fs), val, max_w, lines)
        if ''.join(''.join(out).split()) == ''.join(str(val).split()):
            break
    return fs, out


def _loc_field(cv, lx, yt, label, val, end_x=None):
    """Sub-field ในส่วน สถานที่: label สีเทา 11pt + thin underline + value ซ้าย"""
    end_x = end_x or RX
    C_SUB = HexColor('#666666')
    cv.setFont(F, FS_LBL); cv.setFillColor(C_SUB)
    cv.drawString(lx, Y(yt), label)
    lw = cv.stringWidth(label, F, FS_LBL)
    dot_x1 = lx + lw + 4
    # thin underline แทน dots — ดูสะอาดกว่า
    cv.setStrokeColor(HexColor('#d0d4e8')); cv.setLineWidth(0.4)
    cv.line(dot_x1, Y(yt) - 2, end_x, Y(yt) - 2)
    cv.setLineWidth(1.0)
    if val:
        fs, out = _fit(cv, val, end_x - dot_x1 - 2)
        cv.setFont(F, fs); cv.setFillColor(CF)
        cv.drawString(dot_x1 + 2, Y(yt), out[0])


def _vdots(cv, x, yt, val, end_x):
    _dots(cv, x, yt + 5, end_x)
    if not val:
        return
    vw   = cv.stringWidth(val, F, FS_DAT)
    zone = end_x - x
    vx   = x + (zone - vw) / 2
    cv.setFillColor(white)
    cv.rect(vx - 2, Y(yt) - 2, vw + 4, BOX_DAT + 4, fill=1, stroke=0)
    cv.setFont(F, FS_DAT)
    cv.setFillColor(CF)
    cv.drawString(vx, Y(yt), val)


def _flines_inline(cv, text, label_t, label_lw, extra_yt_list):
    mw_first = RX - (LX + label_lw + 8) - 2
    mw_rest  = RX - LX - 2
    lines    = []

    if text:
        rem = str(text)
        if rem:
            fit = rem
            while len(fit) > 1 and cv.stringWidth(fit, F, FS_DAT) > mw_first:
                fit = fit[:-1]
            lines.append(('first', fit))
            rem = rem[len(fit):]
        while rem and len(lines) - 1 < len(extra_yt_list):
            fit = rem
            while len(fit) > 1 and cv.stringWidth(fit, F, FS_DAT) > mw_rest:
                fit = fit[:-1]
            lines.append(('rest', fit))
            rem = rem[len(fit):]

    dot_x1_first = LX + label_lw + 8
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(dot_x1_first, Y(label_t) - 2, RX, Y(label_t) - 2)
    cv.setLineWidth(1.0)
    if lines and lines[0][0] == 'first' and lines[0][1]:
        val0 = lines[0][1]
        vw0  = cv.stringWidth(val0, F, FS_DAT)
        cv.setFillColor(white)
        cv.rect(dot_x1_first, Y(label_t) - 3, vw0 + 4, BOX_DAT + 4, fill=1, stroke=0)
        cv.setFont(F, FS_DAT); cv.setFillColor(CF)
        cv.drawString(dot_x1_first + 2, Y(label_t), val0)

    rest_vals = [ln[1] for ln in lines if ln[0] == 'rest']
    for i, yt in enumerate(extra_yt_list):
        _fdots(cv, yt)
        if i < len(rest_vals):
            val = rest_vals[i]
            tw  = cv.stringWidth(val, F, FS_DAT)
            cv.setFillColor(white)
            cv.rect(LX - 1, Y(yt) - 2, tw + 4, BOX_DAT + 3, fill=1, stroke=0)
            cv.setFont(F, FS_DAT); cv.setFillColor(CF)
            cv.drawString(LX, Y(yt) + 1, val)


def _split_items(v):
    """Split textarea value (newline-separated) into list."""
    s = str(v or '').strip()
    parts = [p.strip() for p in s.replace('\r\n', '\n').replace('\r', '\n').split('\n') if p.strip()]
    return parts or ([s] if s else [])


def _split_csv(v):
    """Split comma-separated value into list."""
    s = str(v or '').strip()
    return [p.strip() for p in s.split(',') if p.strip()]


_QTY_RE = re.compile(r'^(.*?\S)\s*[,:xX×-]?\s*(\d{1,4})\s*ฉบับ\s*$')


def _with_qty(lines, total_qty=None):
    """รายการ → [(ข้อความ, จำนวน)]
    จำนวนอ่านจากท้ายบรรทัด "… N ฉบับ" (ใบนำส่งเอกสารส่งมาในรูปนี้) ; รายการเดียวและฟอร์มระบุ "จำนวน" → ใช้ค่านั้น ; นอกนั้น 1
    (เดิมพิมพ์ 1 ทุกแถวเสมอ แม้ข้อความจะเขียนว่า 2 ฉบับ)"""
    out = []
    for ln in lines:
        m = _QTY_RE.match(str(ln))
        out.append((m.group(1), m.group(2)) if m else (str(ln), None))
    try:
        tq = int(float(str(total_qty)))
    except (TypeError, ValueError):
        tq = 0
    if len(out) == 1 and out[0][1] is None and tq > 1:
        out[0] = (out[0][0], str(tq))
    return [(t, q or '1') for t, q in out]


COL_NUM  = LX + 35
COL_QTY  = RX - 68       # เดิม 52 — หัวคอลัมน์ "จำนวน (ฉบับ)" ล้นขอบตาราง
MAX_ITEM_LINES = 30      # ต่อหนึ่งรายการ — น้อยกว่าหน้าต่อหนึ่งหน้า (39 แถว) หน้าต่อจึงคืบหน้าเสมอ


def _item_lines(cv, items, fs):
    """ข้อความของแต่ละรายการตัดเป็นบรรทัดตามความกว้างช่อง (เดิมบรรทัดเดียว ชื่อยาวขึ้น "…")"""
    return [wrap_text(lambda t: cv.stringWidth(t, F, fs), _s(it[0]), COL_QTY - COL_NUM - 12, MAX_ITEM_LINES) for it in items]


def _draw_doc_table(cv, items, t_start, t_end, start_no=1, more=0):
    """Draw numbered document table: ลำดับ | รายการเอกสาร | จำนวน (ฉบับ)
    items = [(ข้อความ, จำนวน)] ; start_no = เลขลำดับของแถวแรก ; more = จำนวนรายการที่ยังเหลือ (พิมพ์บอกในแถวสุดท้าย)
    รายการที่ชื่อยาวใช้หลายแถว ; คืนจำนวนรายการที่วาดได้ (ไม่แบ่งรายการข้ามหน้า)"""
    HEADER_H = 20
    ROW_H    = 16
    FS_TBL   = th_pt(14)

    BOX_T    = BOX_DAT
    max_rows = max(1, int((t_end - t_start - HEADER_H) / ROW_H))
    # [2026-12-17] เกินตารางไม่กี่แถว → ย่อแถว/ตัวอักษรให้จบในหน้าเดียว (เช่น สิ่งนำกลับ 5 รายการ เดิมได้ 3 แถว + "ต่อหน้าถัดไป")
    lines = _item_lines(cv, items, FS_TBL)
    total = sum(map(len, lines))
    if not more and total > max_rows:
        small = _item_lines(cv, items, th_pt(13))
        n = sum(map(len, small))
        if (t_end - t_start - HEADER_H - 4) / n >= 13.2:
            ROW_H, FS_TBL, BOX_T = 13.2, th_pt(13), th_box(13)
            lines, total, max_rows = small, n, n
    fit_rows = max_rows - 1 if (more or total > max_rows) else max_rows   # เหลือแถวสุดท้ายไว้บอกว่ามีต่อ
    row_items, used = [], 0
    for it, ln in zip(items, lines):
        if used + len(ln) > fit_rows:
            break
        row_items.append((it, ln, used))
        used += len(ln)
    left = len(items) - len(row_items) + more

    # ── Header ────────────────────────────────────────────────────────────────
    h_bot = Y(t_start + HEADER_H)   # bottom-left y of header rect
    cv.setFillColor(C_BAND)
    cv.rect(LX, h_bot, RX - LX, HEADER_H, fill=1, stroke=0)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.6)
    cv.rect(LX, h_bot, RX - LX, HEADER_H, fill=0, stroke=1)

    hdr_text_y = h_bot + (HEADER_H - BOX_T) / 2
    cv.setFont(FB, FS_TBL); cv.setFillColor(C_ACCENT)

    lbl_n = L('ลำดับ')
    nw = cv.stringWidth(lbl_n, FB, FS_TBL)
    cv.drawString(LX + (COL_NUM - LX - nw) / 2, hdr_text_y, lbl_n)

    cv.drawString(COL_NUM + 6, hdr_text_y, L('รายการเอกสาร'))

    lbl_q = L('จำนวน (ฉบับ)')
    qw = cv.stringWidth(lbl_q, FB, FS_TBL)
    cv.drawString(COL_QTY + (RX - COL_QTY - qw) / 2, hdr_text_y, lbl_q)

    # Vertical dividers in header
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(COL_NUM, Y(t_start), COL_NUM, h_bot)
    cv.line(COL_QTY, Y(t_start), COL_QTY, h_bot)

    # ── Data rows ─────────────────────────────────────────────────────────────
    for i, (it, ln, at) in enumerate(row_items):
        r_top = Y(t_start + HEADER_H + at * ROW_H)
        r_bot = r_top - len(ln) * ROW_H
        text_y = r_top - ROW_H + (ROW_H - BOX_T) / 2   # บรรทัดแรก — เลขลำดับและจำนวนอยู่บรรทัดนี้
        if i % 2 == 1:
            cv.setFillColor(HexColor('#f4f5ff'))
            cv.rect(LX, r_bot, RX - LX, r_top - r_bot, fill=1, stroke=0)
        cv.setStrokeColor(HexColor('#e0e0e8')); cv.setLineWidth(0.3)
        cv.line(LX, r_bot, RX, r_bot)
        cv.line(COL_NUM, r_top, COL_NUM, r_bot)
        cv.line(COL_QTY, r_top, COL_QTY, r_bot)

        cv.setFont(F, FS_TBL); cv.setFillColor(C)
        cv.drawCentredString((LX + COL_NUM) / 2, text_y, str(start_no + i))
        cv.drawCentredString((COL_QTY + RX) / 2, text_y, str(it[1]))
        cv.setFillColor(CF)
        for k, txt in enumerate(ln):
            cv.drawString(COL_NUM + 6, text_y - k * ROW_H, txt)

    for i in range(used, max_rows):
        r_bot = Y(t_start + HEADER_H + (i + 1) * ROW_H)
        r_top = r_bot + ROW_H
        if i == used and left > 0:
            # รายการไม่พอตาราง → บอกว่ามีต่อ (เดิมรายการที่เกินหายไปเฉย ๆ)
            cv.setStrokeColor(HexColor('#e0e0e8')); cv.setLineWidth(0.3)
            cv.line(LX, r_bot, RX, r_bot)
            cv.setFont(FB, FS_TBL); cv.setFillColor(C_ACCENT)
            cv.drawString(COL_NUM + 6, r_bot + (ROW_H - BOX_T) / 2, L('มีต่อหน้าถัดไปอีก {จำนวน} รายการ', {'จำนวน': left}))
        else:
            # empty filler row — แสดง grid เบาๆ เพื่อ fill space
            cv.setStrokeColor(HexColor('#eceeff')); cv.setLineWidth(0.2)
            cv.line(LX, r_bot, RX, r_bot)
            cv.line(COL_NUM, r_top, COL_NUM, r_bot)
            cv.line(COL_QTY, r_top, COL_QTY, r_bot)

    # ── Outer border (full allocated height) ──────────────────────────────────
    full_h = HEADER_H + max_rows * ROW_H
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.7)
    cv.rect(LX, Y(t_start + full_h), RX - LX, full_h, fill=0, stroke=1)
    cv.setLineWidth(1.0)
    return len(row_items)


def _rcol_field(cv, lx, yt, label, val, end_x):
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    cv.drawString(lx, Y(yt), label)
    lw = cv.stringWidth(label, F, FS_LBL)
    val_x = lx + lw + 6
    # Clean thin underline for field area (แทน dots — ดูสะอาดกว่า)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(val_x, Y(yt) - 2, end_x, Y(yt) - 2)
    cv.setLineWidth(1.0)
    if val:
        fs, out = _fit(cv, val, end_x - val_x)
        cv.setFont(F, fs); cv.setFillColor(CF)
        cv.drawCentredString((val_x + end_x) / 2, Y(yt), out[0])


def _sep(cv, t, color=None, lw=0.5):
    """วาด separator line ที่ t"""
    cv.setStrokeColor(color or C_SEP)
    cv.setLineWidth(lw)
    cv.line(LX, Y(t), RX, Y(t))
    cv.setLineWidth(1.0)


def _accent_bar(cv, t):
    """วาด left accent bar (แถบสีน้ำเงิน) ซ้ายของ section header"""
    cv.setFillColor(C_ACCENT)
    cv.rect(42, Y(t) - 1, 4, 15, fill=1, stroke=0)


# ════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════

def _draw_receive_qr(cv, url, size=56):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics import renderPDF
    w = QrCodeWidget(url, barLevel='M')
    x0, y0, x1, y1 = w.getBounds()
    dr = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    dr.add(w)
    renderPDF.draw(dr, cv, LX - 4, Y(14) - size)
    cv.setFont(F, th_pt(9)); cv.setFillColor(HexColor('#555555'))
    cv.drawString(LX + size, Y(14) - 22, L('สแกนเมื่อได้รับ'))
    cv.drawString(LX + size, Y(14) - 33, L('สิ่งที่นำกลับคืน'))


def generate_messenger_pdf(data):
    """
    สร้าง PDF ใบสั่งงาน Messenger & Logistic
    Layout พิกัดวัดจาก PDF ต้นแบบ (v16) + visual polish (v17)
    """
    _register_fonts()

    d   = data or {}
    buf = io.BytesIO()
    cv  = canvas.Canvas(buf, pagesize=A4)

    # ── Watermark (วาดก่อนสุด อยู่ด้านหลัง) ─────────────────────────────
    try:
        wm = ImageReader(io.BytesIO(_messenger_watermark()))   # ความจางตาม WATERMARK_OPACITY (template_utils)
        cv.drawImage(wm, 60, Y(380) - 220, width=460, height=220,
                     preserveAspectRatio=True, mask='auto')
    except Exception as e:
        logger.debug(f"Watermark load ล้มเหลว: {e}")

    # ── Logo (top-right) ──────────────────────────────────────────────────
    try:
        logo = ImageReader(io.BytesIO(base64.b64decode(SCM_LOGO_B64)))
        cv.drawImage(logo, RX - 90, Y(18) - 45, width=90, height=45,
                     preserveAspectRatio=True, mask='auto')
    except Exception as e:
        logger.debug(f"Logo load ล้มเหลว: {e}")

    # ── [2026-12-17] QR รับคืน (มุมซ้ายบน) — GAS ส่ง receiveUrl เมื่อมีสิ่งที่นำกลับ ; สแกน = เปิดสัญญาที่แท็บ นำส่ง / นำกลับ ──
    if _s(d.get('receiveUrl')):
        try:
            _draw_receive_qr(cv, _s(d.get('receiveUrl')))
        except Exception as e:
            logger.warning(f"QR รับคืน ล้มเหลว: {e}")

    # ── Background bands (วาดก่อน text ทั้งหมด) ──────────────────────────
    # Entity section — no border box (ลบกรอบสีฟ้าออก)

    # หมายเหตุ (ถ้ามี) ได้บรรทัดของตัวเองใต้ผู้ติดต่อ — ส่วนลงนามเลื่อนลง SHIFT pt
    remarks = _s(d.get('remarks'))
    SHIFT = 18 if remarks else 0

    # Signature section band
    cv.setFillColor(C_BAND_SIG)
    cv.rect(LX, Y(804 + SHIFT), RX - LX, 106, fill=1, stroke=0)   # จากเส้นคั่น (t=698) ถึงใต้บรรทัดผู้อนุมัติ

    cv.setLineWidth(1.0)

    # ── Title: t=63 ───────────────────────────────────────────────────────
    cv.setFont(FB, FS_T)
    cv.setFillColor(C)
    cv.drawCentredString(PW / 2, Y(63), L('ใบสั่งงาน Messenger & Logistic'))

    # Title accent underline
    cv.setStrokeColor(C_ACCENT)
    cv.setLineWidth(1.5)
    cv.line(LX + 30, Y(73), RX - 30, Y(73))
    cv.setLineWidth(1.0)

    # ── Entity checkboxes ─────────────────────────────────────────────────
    ent = _s(d.get('entity'), '').lower().replace(' ', '').replace('-', '')
    _ENTITY_NORM = {
        'scmtech': 'scmtech', 'scmt': 'scmtech',
        'scms': 'scms',
        'scmc': 'scmc',
        'holding': 'holding',
        'cyber': 'cyber',
        'bc': 'bc',
        'b2b': 'b2b',
        'fahcloud': 'fahcloud',
    }
    ent = _ENTITY_NORM.get(ent, ent)

    # ไม่มีช่อง SCM V1 — ผู้ใช้สั่งเอาออกจากใบสั่งงาน (2026-12-24)
    _LABEL_X = [69.0, 192.8, 316.6, 440.5]
    _ENT_ROW1 = [('SCM Tech', 'scmtech'), ('SCM S', 'scms'),
                 ('SCM C',    'scmc'),    ('Holding', 'holding')]
    _ENT_ROW2 = [('Cyber', 'cyber'), ('BC', 'bc'),
                 ('B2B',   'b2b'),   ('Fahcloud', 'fahcloud')]

    for i, (label, key) in enumerate(_ENT_ROW1):
        _chk(cv, _LABEL_X[i] - 20, 105, key == ent, label)

    for i, (label, key) in enumerate(_ENT_ROW2):
        _chk(cv, _LABEL_X[i] - 20, 133, key == ent, label)

    # Separator after entity band
    _sep(cv, 152)   # 158 ทับการันต์ของ "รถยนต์"

    # ── Vehicle/Urgency/Dates section band (t=159–248) ────────────────────
    VSEC_TOP = 159
    VSEC_BOT = 248
    VRT_DIV  = 303    # vertical divider x: left=checkboxes, right=date/PR

    # (no border box — underlines on each field are sufficient)

    # ── Vehicle type: t=188 ───────────────────────────────────────────────
    veh = d.get('vehicleType', 'car')
    _veh    = str(veh or 'car').lower().strip()
    is_car  = _veh in ['car', 'รถยนต์']
    is_moto = _veh in ['motorcycle', 'motorbike', 'รถมอเตอร์ไซค์', 'รถมอเตอร์ไซด์',
                       'รถมอเตอร์', 'มอเตอร์ไซค์', 'มอเตอร์ไซด์', 'motocycle']
    if not is_car and not is_moto:
        is_car = True

    if d.get('vehicle_car') is True:        is_car, is_moto = True, False
    if d.get('vehicle_motorcycle') is True: is_car, is_moto = False, True

    T_VEH = 168

    _paren_chk(cv, 50, T_VEH, is_car, L('รถยนต์'))
    _paren_chk(cv, 165, T_VEH, is_moto, L('รถมอเตอร์ไซค์'))

    _rcol_field(cv, 310, T_VEH, L('เลข PR :'), _s(d.get('contractNumber')), RX)

    # ── Urgency: t=216 ───────────────────────────────────────────────────
    urg = d.get('isUrgent') in [True, 'TRUE', 'true', '1']
    if d.get('urgent_true') is True:  urg = True
    if d.get('urgent_false') is True: urg = False

    T_URG = 190

    _paren_chk(cv, 50, T_URG, urg, L('ด่วน'))
    _paren_chk(cv, 165, T_URG, not urg, L('ไม่ด่วน'))

    _rcol_field(cv, 310, T_URG, L('วันที่สั่งงาน :'), _s(d.get('orderDate', _tbe())), RX)

    # ── วันที่ดำเนินงาน: t=212 (22pt gap) ────────────────────────────────
    T_OPD = 212
    job = _s(d.get('jobType'))   # ส่ง / รับ / รับและส่ง (ติ๊กทั้งสองช่อง)
    _paren_chk(cv, 50, T_OPD, 'ส่ง' in job, L('ส่งเอกสาร'))
    _paren_chk(cv, 165, T_OPD, 'รับ' in job, L('รับเอกสาร'))
    _rcol_field(cv, 310, T_OPD, L('วันที่ดำเนินงาน :'), _s(d.get('operationDate')), RX)

    # ── ชื่อเจ้าหน้าที่: t=234 ───────────────────────────────────────────
    T_MSG = 234
    lbl_msg = L('ชื่อเจ้าหน้าที่ (Messenger / Logistic):')
    cv.setFont(FB, FS_LBL); cv.setFillColor(C)
    cv.drawString(LX, Y(T_MSG), lbl_msg)
    lw_msg = cv.stringWidth(lbl_msg, FB, FS_LBL)
    nm_val = _s(d.get('messengerName', ''))   # ค่าเริ่มต้นมาจาก web app (หน้า Admin)
    val_nm_x = LX + lw_msg + 8
    # clean underline line
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(val_nm_x, Y(T_MSG) - 2, RX, Y(T_MSG) - 2)
    cv.setLineWidth(1.0)
    if nm_val:
        fs, out = _fit(cv, nm_val, RX - val_nm_x)
        cv.setFont(F, fs); cv.setFillColor(CF)
        cv.drawCentredString((val_nm_x + RX) / 2, Y(T_MSG), out[0])

    # Separator before content sections
    _sep(cv, 249)   # 256 ทับวรรณยุกต์ของหัวข้อ

    # ── รายละเอียดของงาน: label t=267, table t=280–490 (11 rows) ──────────
    _accent_bar(cv, 267)
    cv.setFont(FB, FS_LBL); cv.setFillColor(C)
    cv.drawString(LX, Y(267), L('รายละเอียดของงานที่ให้ไปรับ-ส่ง:'))
    job_items = _with_qty(_split_items(d.get('jobDetail')), d.get('qty'))
    job_done  = _draw_doc_table(cv, job_items, 280, 490)

    # ── สิ่งที่นำกลับ: label t=494, table t=507–597 ─────────────────────
    _accent_bar(cv, 494)
    cv.setFont(FB, FS_LBL); cv.setFillColor(C)
    cv.drawString(LX, Y(494), L('สิ่งที่นำกลับ :'))
    _ret_raw  = str(d.get('returnItems') or '')
    ret_items = _with_qty(_split_items(_ret_raw) if '\n' in _ret_raw else _split_csv(_ret_raw))
    ret_done  = _draw_doc_table(cv, ret_items, 507, 597)

    # ── สถานที่: แบ่งช่องแยก (t=601–677) ────────────────────────────────────
    _accent_bar(cv, 607)
    cv.setFont(FB, FS_LBL); cv.setFillColor(C)
    cv.drawString(LX, Y(607), L('สถานที่ ส่งงาน-รับงาน:'))

    # บริษัท / สถานที่ (t=622)
    _loc_field(cv, LX + 8, 622, L('บริษัท / สถานที่ :'),
               _s(d.get('locationCompany', d.get('location'))))

    # ที่อยู่ (t=640 + overflow t=658) — fallback to old field name 'locationDetail'
    addr = _s(d.get('locationAddress', d.get('locationDetail')))
    x_a  = LX + 8 + cv.stringWidth(L('ที่อยู่ :'), F, FS_LBL) + 4
    fs_a, out_a = _fit(cv, addr, RX - x_a - 2, lines=2) if addr else (FS_DAT, [])
    _loc_field(cv, LX + 8, 640, L('ที่อยู่ :'), '')
    if len(out_a) > 1:
        _loc_field(cv, LX + 4, 658, '', '')
    cv.setFont(F, fs_a); cv.setFillColor(CF)
    for ln, x, t in zip(out_a, (x_a + 2, LX + 10), (640, 658)):
        cv.drawString(x, Y(t), ln)

    # ผู้ติดต่อ / โทร split (t=677) — fallback to old field names
    T_CT = 677
    CT_MID = LX + (RX - LX) * 0.52
    _loc_field(cv, LX + 8, T_CT, L('ผู้ติดต่อ :'),
               _s(d.get('locationContact', d.get('contactPerson'))), end_x=CT_MID - 4)
    _loc_field(cv, CT_MID + 2, T_CT, L('โทร :'),
               _s(d.get('locationPhone', d.get('contactPhone'))))

    if remarks:
        _loc_field(cv, LX + 8, T_CT + 19, L('หมายเหตุ :'), remarks)

    # Separator before signature section
    _sep(cv, 698 + SHIFT, color=C_BAND_BDR, lw=1.0)

    # ── Signature section ─────────────────────────────────────────────────
    SIG_MID = 305

    # ผู้รับเอกสาร: t=712
    T_SIG1 = 712 + SHIFT
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    lbl_recv = L('ผู้รับเอกสาร :')
    cv.drawString(LX, Y(T_SIG1), lbl_recv)
    lw_recv = cv.stringWidth(lbl_recv, F, FS_LBL)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(LX + lw_recv + 2, Y(T_SIG1) - 2, SIG_MID - 5, Y(T_SIG1) - 2)
    cv.setLineWidth(1.0)
    lbl_recv2 = L('/วันที่รับเอกสาร')
    cv.drawString(SIG_MID, Y(T_SIG1), lbl_recv2)
    lw_recv2 = cv.stringWidth(lbl_recv2, F, FS_LBL)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(SIG_MID + lw_recv2 + 2, Y(T_SIG1) - 2, RX, Y(T_SIG1) - 2)
    cv.setLineWidth(1.0)

    # ผู้สั่งงาน / วันที่สั่งงาน: t=740
    T_SIG2 = 740 + SHIFT
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    lbl_ord = L('ผู้สั่งงาน / วันที่สั่งงาน :')
    cv.drawString(LX, Y(T_SIG2), lbl_ord)
    lw_ord = cv.stringWidth(lbl_ord, F, FS_LBL)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(LX + lw_ord + 4, Y(T_SIG2) - 2, SIG_MID - 5, Y(T_SIG2) - 2)
    cv.setLineWidth(1.0)
    nm_ord = _s(d.get('ordererName'))
    fs, out = _fit(cv, nm_ord, SIG_MID - 5 - (LX + lw_ord + 4), font=FB)
    cv.setFont(FB, fs); cv.setFillColor(CF)
    cv.drawString(LX + lw_ord + 4, Y(T_SIG2), out[0])
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    cv.drawString(SIG_MID, Y(T_SIG2), '/')
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(SIG_MID + 8, Y(T_SIG2) - 2, RX, Y(T_SIG2) - 2)
    cv.setLineWidth(1.0)

    # ผู้สั่งงาน / วันที่ดำเนินงานเสร็จสิ้น: t=768
    T_SIG3 = 768 + SHIFT
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    lbl_fin = L('ผู้สั่งงาน / วันที่ดำเนินงานเสร็จสิ้น :')
    cv.drawString(LX, Y(T_SIG3), lbl_fin)
    lw_fin = cv.stringWidth(lbl_fin, F, FS_LBL)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(LX + lw_fin + 2, Y(T_SIG3) - 2, SIG_MID - 5, Y(T_SIG3) - 2)
    cv.setLineWidth(1.0)
    cv.drawString(SIG_MID, Y(T_SIG3), '/')
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(SIG_MID + 8, Y(T_SIG3) - 2, RX, Y(T_SIG3) - 2)
    cv.setLineWidth(1.0)

    # ผู้อนุมัติ: t=796
    T_SIG4 = 796 + SHIFT
    cv.setFont(F, FS_LBL); cv.setFillColor(C)
    lbl_apv = L('ผู้อนุมัติ :')
    cv.drawString(LX, Y(T_SIG4), lbl_apv)
    lw_apv = cv.stringWidth(lbl_apv, F, FS_LBL)
    cv.setStrokeColor(C_BAND_BDR); cv.setLineWidth(0.5)
    cv.line(LX + lw_apv + 2, Y(T_SIG4) - 2, RX, Y(T_SIG4) - 2)
    cv.setLineWidth(1.0)
    fs, out = _fit(cv, _s(d.get('approverName')), RX - (LX + lw_apv + 4), font=FB)
    cv.setFont(FB, fs); cv.setFillColor(CF)
    cv.drawString(LX + lw_apv + 4, Y(T_SIG4), out[0])

    # ── Footer ────────────────────────────────────────────────────────────
    cv.setFont(F, FS_FOOT); cv.setFillColor(CL)
    cv.drawCentredString(
        PW / 2, 9,
        f"{L('ใบสั่งงาน Messenger & Logistic — Contract Tracker Pro')}  |  Generated: {_tbe()}"
    )

    # ── หน้าต่อ: รายการที่ไม่พอตารางหน้าแรก ──
    rest = [(L('รายละเอียดของงานที่ให้ไปรับ-ส่ง (ต่อ)'), job_items, job_done),
            (L('สิ่งที่นำกลับ (ต่อ)'), ret_items, ret_done)]
    while any(done < len(items) for _, items, done in rest):
        cv.showPage()
        cv.setFont(FB, FS_T); cv.setFillColor(C)
        cv.drawCentredString(PW / 2, Y(63), L('ใบสั่งงาน Messenger & Logistic (ต่อ)'))
        cv.setStrokeColor(C_ACCENT); cv.setLineWidth(1.5)
        cv.line(LX + 30, Y(73), RX - 30, Y(73)); cv.setLineWidth(1.0)
        pr = _s(d.get('contractNumber'))
        if pr:
            cv.setFont(F, FS_LBL); cv.setFillColor(C)
            cv.drawRightString(RX, Y(92), L('เลข PR :') + ' ' + pr)
        t = 110
        nxt = []
        for title, items, done in rest:
            remaining = items[done:]
            sizes = [len(x) for x in _item_lines(cv, remaining, th_pt(14))]
            rows_here = int((780 - (t + 13) - 20) / 16)
            if remaining and t < 700 and (sizes[0] < rows_here or sum(sizes) <= rows_here):   # รายการแรกต้องลงได้ ไม่งั้นไปหน้าใหม่
                _accent_bar(cv, t)
                cv.setFont(FB, FS_LBL); cv.setFillColor(C)
                cv.drawString(LX, Y(t), title)
                t_end = t + 13 + 20 + 16 * min(sum(sizes), rows_here)
                n = _draw_doc_table(cv, remaining, t + 13, t_end, start_no=done + 1)
                done += n
                t = t_end + 22
            nxt.append((title, items, done))
        rest = nxt

    cv.save()
    buf.seek(0)
    return buf.getvalue()
