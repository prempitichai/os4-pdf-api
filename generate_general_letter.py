#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# VERSION: v4-multipage
"""
generate_general_letter.py — หนังสือทั่วไป (General Letter)
═══════════════════════════════════════════════════════════
ใช้ template_utils shared module (WeasyPrint + entity template overlay)
Layout อิงจาก หนังสือขอถอนหลักประกัน (BG Withdraw)

★ v2 (22/04/69) — Digital Signature + Stamp:
  - เพิ่ม params: signatureKey, stampKey
  - ใช้ build_sig_closing_with_image() แทน sig_closing()

★ v3 (24/04/69) [S41] — Defense-in-Depth Field Aliases:
  รับ field ได้ทั้งชื่อเก่าและชื่อใหม่จาก GAS:
    title              ← title | subject | letterSubject  (fallback 3 ชั้น)
    recipientName      ← recipientName | letterRecipient | recipient
    bodyParagraphs     ← bodyParagraphs | letterBody | body
    signatureKey       ← signatureKey  (ถ้า useSignature=true → 'pitichai')
    stampKey           ← stampKey | stampType
  ถ้า GAS ยังไม่ได้ map → ฝั่ง Python ก็ยัง handle ได้ (defense)

POST /generate_general_letter
  Input (เลือกได้ตามชุดไหน):
    entityKey, docNumber, docDate, writtenAt,
    title | subject | letterSubject,
    subject,
    recipientName | letterRecipient | recipient,
    bodyParagraphs | letterBody | body,
    references | letterReferences,           — "อ้างถึง": list หรือข้อความหลายบรรทัด
    signerName, signerPosition,
    signatureKey,                            — string key ของลายเซ็น
    useSignature (bool) → signatureKey='pitichai' (ถ้าเดินเข้ามา),
    stampKey | stampType,
  Output: { success, pdfBase64, fileName, features }

★ เนื้อหาเยอะ → ลายเซ็นเลื่อนลงตาม (WeasyPrint จัดให้อัตโนมัติ)
★ overlay บน entity template (logo + watermark ตามบริษัท)

★ v4 (2026-10) — หนังสือยาวเกิน 1 หน้า + TH Sarabun New 14:
  เดิมซ้อนหัวกระดาษเฉพาะหน้าแรกของเนื้อหา → ส่วนที่เกินหน้า 1 (รวมคำลงท้าย/ลายเซ็น) หายจาก PDF
  ตอนนี้ build_css() ใช้ขอบกระดาษจริง และ merge_on_template() ซ้อนหัวกระดาษทุกหน้า
  ขนาดตัวอักษรกำหนดที่ template_utils (BODY_PT = TH Sarabun New 14 แบบ Word)
"""

import base64
import logging
from datetime import datetime
from flask import request, jsonify
from doc_texts import S
from page_layout import line_align
from template_utils import (
    merge_on_template, html_to_pdf, build_css, build_html,
    fmt, fmt_date_th, sig_closing, justify_html, para_kind,
    company_name,
)

# ★ v2 — import signature/stamp helper
from signature_stamp import (
    build_sig_closing_with_image,
    validate_signature_key,
    validate_stamp_key,
)

logger = logging.getLogger(__name__)


def _today_th():
    """วันที่ปัจจุบัน format Thai เต็ม"""
    now = datetime.now()
    months = [
        'มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน',
        'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม'
    ]
    return f'{now.day} {months[now.month - 1]} พ.ศ.{now.year + 543}'


def _esc(s):
    """Escape HTML"""
    return (str(s or '')
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;')
            .replace('"', '&quot;'))


# ══════════════════════════════════════════════════════════════════════
# [S41 v3] HELPER — Pick first non-empty value from multiple aliases
# ══════════════════════════════════════════════════════════════════════

def _pick(data, *keys):
    """
    คืนค่าแรกที่ไม่ว่างจาก keys ที่ระบุ (Defense-in-Depth)

    Example:
        recipient = _pick(data, 'recipientName', 'letterRecipient', 'recipient')
        → คืนค่าแรกที่ข้อมูลไม่ว่าง หรือ '' ถ้าทั้งหมดว่าง
    """
    for k in keys:
        v = data.get(k)
        if v is not None and str(v).strip():
            return v
    return ''


# ══════════════════════════════════════════════════════════════════════
# "อ้างถึง" — เดิม GAS ส่ง references มาแต่ไม่ถูกพิมพ์ใน PDF
# ══════════════════════════════════════════════════════════════════════

# ความสามารถที่ route นี้รองรับ — ส่งกลับใน response ให้ GAS รู้ว่าบริการรุ่นนี้พิมพ์ "อ้างถึง" ได้
# และหนังสือยาวหลายหน้าได้ ('multipage')
FEATURES = ['references', 'multipage']


def _references(data):
    """รายการอ้างถึง: list หรือข้อความหลายบรรทัด → list ของข้อความที่ไม่ว่าง (สูงสุด 20)"""
    raw = data.get('references')
    if raw is None or raw == '':
        raw = data.get('letterReferences') or []
    if isinstance(raw, str):
        raw = raw.splitlines()
    if not isinstance(raw, (list, tuple)):
        return []
    return [str(r).strip() for r in raw if r is not None and str(r).strip()][:20]


def _references_html(refs):
    """บรรทัด "อ้างถึง" ใต้ "เรียน" — รายการเดียวไม่ใส่เลขลำดับ"""
    if not refs:
        return ''
    if len(refs) == 1:
        value = _esc(refs[0])
    else:
        value = '<br>'.join(f'{i}. {_esc(r)}' for i, r in enumerate(refs, 1))
    return (f'<div class="subject-line"><span class="subject-label">{S("ref.l", "อ้างถึง")}</span>'
            f'<span class="subject-value">{value}</span></div>')


# ══════════════════════════════════════════════════════════════════════
# BUILD HTML — layout เหมือนหนังสือขอถอน BG
# ══════════════════════════════════════════════════════════════════════

def _build_general_letter_html(data):
    """สร้าง HTML หนังสือทั่วไป — ใช้ class จาก build_css() ของ template_utils"""

    entity_key = str(data.get('entityKey', '') or '')
    entity_name = _pick(data, 'writtenAt') or company_name(entity_key)

    # ─────────────────────────────────────────────────────────────────
    # [S41 v3] Defense-in-Depth: รับ field ได้ทั้งชื่อเก่าและใหม่
    # ─────────────────────────────────────────────────────────────────

    # title: กลางเอกสาร (bold ใหญ่)
    title = _pick(data, 'title', 'subject', 'letterSubject') or 'หนังสือทั่วไป'
    title = _esc(title)

    # doc_number / doc_date: เหมือนเดิม
    doc_number = _esc(data.get('docNumber', ''))
    doc_date = _esc(data.get('docDate', '') or _today_th())

    # subject: "เรื่อง"
    subject = _esc(_pick(data, 'subject', 'letterSubject'))

    # recipientName: "เรียน" — รับได้ 3 ชื่อ
    recipient = _esc(_pick(data, 'recipientName', 'letterRecipient', 'recipient'))

    # references: "อ้างถึง" — รับ list หรือข้อความหลายบรรทัด (GAS ส่ง list)
    refs = _references(data)

    # signerName / signerPosition
    signer_name = _pick(data, 'signerName', 'companySignerName', 'signer1')
    signer_pos = data.get('signerPosition', '') or ''   # ค่าเริ่มต้นมาจาก web app (หน้า Admin)

    # ─────────────────────────────────────────────────────────────────
    # [S41 v3] signature_key: รองรับทั้ง signatureKey โดยตรง
    #          + convert useSignature (bool) → signatureKey='pitichai'
    # ─────────────────────────────────────────────────────────────────
    sig_key = str(data.get('signatureKey', '') or '').strip() or None

    # ★ ถ้าไม่มี signatureKey แต่มี useSignature=True → default pitichai
    if not sig_key:
        use_sig_raw = data.get('useSignature')
        # รับหลายรูปแบบ: True, 'true', 'TRUE', 1
        is_use_sig = (
            use_sig_raw is True
            or str(use_sig_raw).lower() == 'true'
            or use_sig_raw == 1
        )
        if is_use_sig:
            sig_key = 'pitichai'
            logger.info('[S41] useSignature=true → signatureKey=pitichai (default)')

    # ─────────────────────────────────────────────────────────────────
    # [S41 v3] stamp_key: รับได้ทั้ง stampKey และ stampType
    # ─────────────────────────────────────────────────────────────────
    stamp_key = str(_pick(data, 'stampKey', 'stampType')).strip() or None

    # Validate — ถ้า key ผิด → log warning แต่ไม่ fail (fallback = ไม่ใส่)
    sig_ok, sig_err = validate_signature_key(sig_key)
    if not sig_ok:
        logger.warning(f'general_letter signature_key error: {sig_err}')
        sig_key = None
    stamp_ok, stamp_err = validate_stamp_key(stamp_key)
    if not stamp_ok:
        logger.warning(f'general_letter stamp_key error: {stamp_err}')
        stamp_key = None

    # ─────────────────────────────────────────────────────────────────
    # [S41 v3] body: รับได้ 3 ชื่อ — bodyParagraphs / letterBody / body
    # ─────────────────────────────────────────────────────────────────
    body_raw = str(_pick(data, 'bodyParagraphs', 'letterBody', 'body')).strip()
    lines = [p.strip() for p in body_raw.split('\n')] if body_raw else ['(กรุณาระบุเนื้อหา)']
    paras = [p for p in lines if p]
    # บรรทัดว่างในเนื้อหา = เว้นระยะก่อนย่อหน้าถัดไป (เดิมถูกตัดทิ้ง — แบ่งช่วงไม่ได้) ; กติกาเดียวกับเอกสารนโยบาย
    gap_before, seen = set(), 0
    for p in lines:
        if p:
            seen += 1
        elif seen:
            gap_before.add(seen)

    # จัดชิดขอบสองด้านแบบกระจายที่รอยต่อคำไทย (ดู template_utils.justify_html)
    # เลขข้อ / หัวข้อ: จัดเป็นระบบเดียวกับเอกสารนโยบาย (para_kind) — ย่อหน้าธรรมดาเยื้องบรรทัดแรกตามเดิม
    def _para(i, p):
        side, txt = line_align(p)
        if side == 'lr':
            return ('  <div class="gap"></div>\n' if i in gap_before else '') + '  <p class="para lr"><span>%s</span><span>%s</span></p>' % tuple(_esc(x) for x in txt)
        if side:
            return ('  <div class="gap"></div>\n' if i in gap_before else '') + f'  <p class="para {side}">{_esc(txt)}</p>'
        cls, num, rest = para_kind(p, paras[i + 1] if i + 1 < len(paras) else '')
        gap = '  <div class="gap"></div>\n' if i in gap_before else ''
        if not cls:
            return f'{gap}  <p class="para">{justify_html(_esc(p))}</p>'
        return f'{gap}  <p class="para {cls}">{_esc(num)}<span class="sp">&nbsp; </span>{justify_html(_esc(rest))}</p>'   # .sp = ช่องว่างไม่ถูกหดแบบ justify (เดิมเลขข้อติดข้อความ)
    para_html = [_para(i, p) for i, p in enumerate(paras)]
    body_html = '\n'.join(para_html)

    # ─────────────────────────────────────────────────────────────────
    # Sig closing: เลือก variant ตามว่ามี signature/stamp หรือไม่
    # ─────────────────────────────────────────────────────────────────
    if signer_name:
        if sig_key or stamp_key:
            sig_html = build_sig_closing_with_image(
                signer=signer_name,
                position=signer_pos,
                signature_key=sig_key,
                stamp_key=stamp_key,
            )
        else:
            sig_html = sig_closing(signer_name, signer_pos)
    else:
        sig_html = ''

    # ─────────────────────────────────────────────────────────────────
    # Log final payload (debug)
    # ─────────────────────────────────────────────────────────────────
    logger.info(
        f'[S41] GL resolved: title={title[:30]} | recipient={recipient[:30]} | '
        f'body_len={len(body_raw)} | sig={sig_key or "-"} | stamp={stamp_key or "-"}'
    )

    # ── สร้าง page HTML ──
    css = build_css(doc_number=data.get('docNumber', ''))
    # ลายเซ็นไม่ไปอยู่หน้าสุดท้ายลำพัง — ผูกกับย่อหน้าสุดท้าย
    if sig_html:
        body_html = '\n'.join(para_html[:-1])
        sig_html = '<div class="keep-tail">\n' + para_html[-1] + '\n' + sig_html + '\n</div>'
    page = f"""<div class="page">
  {'<div class="doc-number">' + S('no', 'เลขที่ {เลขที่หนังสือ}', {'เลขที่หนังสือ': doc_number}) + '</div>' if doc_number else ''}
  <div class="title">{title}</div>
  <div class="written-at">{S('at', 'เขียนที่ {สถานที่}', {'สถานที่': _esc(entity_name)})}<br>{S('date', 'วันที่ {วันที่หนังสือ}', {'วันที่หนังสือ': doc_date})}</div>
  {'<div class="subject-line"><span class="subject-label">' + S('subject.l', 'เรื่อง') + '</span><span class="subject-value">' + subject + '</span></div>' if subject else ''}
  {'<div class="subject-line"><span class="subject-label">' + S('to.l', 'เรียน') + '</span><span class="subject-value">' + recipient + '</span></div>' if recipient else ''}
  {_references_html(refs)}
{body_html}
  {sig_html}
  <div class="clearfix"></div>
</div>"""

    return build_html(css, page)


# ══════════════════════════════════════════════════════════════════════
# GENERATE PDF
# ══════════════════════════════════════════════════════════════════════

def generate_general_letter_pdf(data):
    """สร้าง General Letter PDF → overlay บน entity template (ทุกหน้า)
    Returns: PDF bytes
    """
    html = _build_general_letter_html(data)
    content_bytes = html_to_pdf(html)

    # overlay บน entity template (logo + watermark ตามบริษัท)
    entity_key = data.get('entityKey', '')
    return merge_on_template(content_bytes, entity_key)


# ══════════════════════════════════════════════════════════════════════
# FLASK ROUTE REGISTRATION
# ══════════════════════════════════════════════════════════════════════

def register_general_letter_routes(app):
    """ลงทะเบียน route สำหรับหนังสือทั่วไป"""

    @app.route('/generate_general_letter', methods=['POST'])
    def api_generate_general_letter():
        try:
            from app import _check_key, _safe_error
            err = _check_key()
            if err:
                return err

            data = request.get_json()
            if not data:
                return jsonify({'success': False, 'message': 'No JSON body'}), 400

            pdf_bytes = generate_general_letter_pdf(data)
            pdf_b64 = base64.b64encode(pdf_bytes).decode('utf-8')

            # ชื่อไฟล์จาก title (fallback: subject → letter)
            title_raw = _pick(data, 'title', 'subject', 'letterSubject') or 'letter'
            safe_title = ''.join(
                ch for ch in str(title_raw)[:40]
                if ch.isalnum() or ch in '_- ' or '\u0e00' <= ch <= '\u0e7f'
            ).strip() or 'letter'
            filename = f'{safe_title}.pdf'

            return jsonify({
                'success':   True,
                'pdfBase64': pdf_b64,
                'fileName':  filename,
                'features':  FEATURES,
            })
        except Exception as e:
            logger.error(f'generate_general_letter error: {e}')
            from app import _safe_error
            return jsonify(_safe_error(e, 'generate_general_letter')), 500
