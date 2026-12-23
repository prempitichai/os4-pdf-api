#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
doc_texts.py — ประโยคในเอกสารที่ผู้ใช้แก้ได้จาก CONTRACT Tracker (ปุ่ม "✏️ แก้ประโยค")
════════════════════════════════════════════════════════════════════════════════
ทุกประโยคคงที่ของเอกสารผ่าน S() (เอกสาร HTML) หรือ L() (ฟอร์มที่วาดด้วย ReportLab):
  • GAS ส่ง texts = {รหัส: ข้อความ} มากับคำขอ → ใช้แทนข้อความเดิม ; ไม่ส่ง = ข้อความในโค้ด (ผลลัพธ์เหมือนเดิมทุกตัวอักษร)
  • ค่าของสัญญาเป็นช่อง {ชื่อ} เติมหลังเลือกข้อความเสมอ — ข้อความที่แก้จึงไม่มีข้อมูลของสัญญาอื่นติดมา
  • คำขอที่มี textList: true (ตัวอย่างบนหน้าจอ) ได้รายการประโยคที่ใช้จริงในเอกสารฉบับนั้นกลับไปด้วย
    [{id, d: ข้อความเดิม, v: {ชื่อช่อง: ค่า}, m: ความยาวสูงสุด (เฉพาะฟอร์มตาราง)}] — จึงไม่มีทะเบียนประโยคแยกให้ต้องดูแล
เน้นข้อความ: **ตัวหนา**  __ตัวหนาขีดเส้นใต้__ ; ขึ้นบรรทัดใหม่ในข้อความ = ขึ้นบรรทัดใหม่ในเอกสาร
รหัส = <เอกสาร>.<ชื่อประโยค> (L: ใช้ข้อความเดิมเป็นชื่อ) — แก้ชื่อประโยคในโค้ดแล้วมาตรฐานที่ผู้ใช้ตั้งไว้จะหลุด
"""
import html
import re
import threading

MAX_LEN = 5000
_ROUTES = {   # path → ชื่อเอกสารในรหัส ; ไม่อยู่ในนี้ (อ.ส.4, รายงานการประชุม) = แก้ประโยคไม่ได้
    '/generate_bg_withdraw': 'bgw', '/generate_power_of_attorney': 'poa', '/generate_general_letter': 'letter',
    '/generate_warning_letter': 'warn', '/generate_training_agreement': 'train', '/generate_request_doc': 'reqdoc',
    '/generate_lg': 'lg', '/generate_bg_delivery': 'bgdeliver', '/generate_pettycash': 'petty', '/generate_messenger': 'messenger',
}
_st = threading.local()
_VAR = re.compile(r'\{([^{}\n]{1,40})\}')


def begin(path='', data=None):
    """เริ่มคำขอใหม่ (app.before_request) — ล้างของคำขอก่อนเสมอ"""
    data = data if isinstance(data, dict) else {}
    texts = data.get('texts')
    _st.doc = _ROUTES.get(path, '')
    _st.lay = _st.doc or (str(data.get('textDoc') or '') if path == '/generate_meeting_minutes' else '')   # ชนิดเอกสารของ page_layout
    _st.only = {}
    _st.texts = {str(k): v.replace('\r', '')[:MAX_LEN] for k, v in texts.items() if isinstance(v, str)} if isinstance(texts, dict) else {}
    _st.used = {} if (_st.lay and data.get('textList')) else None


def listed():
    used = getattr(_st, 'used', None)
    return list(used.values()) if used else []


def _plain(v):
    """ค่าในช่อง (HTML) → ข้อความที่แสดงบนหน้าจอ"""
    return re.sub(r'[ \u00a0]+', ' ', html.unescape(re.sub(r'<[^>]+>', '', str(v)))).strip()


def _pick(tid, tpl, v, limit=0):
    key = '%s.%s' % (getattr(_st, 'doc', ''), tid)
    used = getattr(_st, 'used', None)
    if used is not None and key not in used and tpl and getattr(_st, 'doc', ''):
        used[key] = dict({'id': key, 'd': tpl, 'v': {k: _plain(x) for k, x in v.items()}}, **({'m': limit} if limit else {}))
    t = getattr(_st, 'texts', {}).get(key)
    if t is None:
        return tpl
    return t[:limit] if limit else t


def _fill(t, v):
    return _VAR.sub(lambda m: str(v[m.group(1)]) if m.group(1) in v else m.group(0), t)


def S(tid, tpl, v=None):
    """ประโยคในเอกสาร HTML — ค่าใน v เป็น HTML ที่ escape แล้ว ; คืน HTML"""
    v = v or {}
    t = html.escape(_pick(tid, tpl, v), quote=True)
    t = re.sub(r'(?<!\*)\*\*([^*]+?)\*\*(?!\*)', r'<b>\1</b>', t)
    t = re.sub(r'(?<!_)__([^_]+?)__(?!_)', r'<b class="ul">\1</b>', t)
    return _fill(t.replace('\n', '<br>'), v)


def P(tid, tpl, v=None, cls=''):
    """S() เป็นย่อหน้า <p> — ผู้ใช้ลบข้อความจนว่าง = ไม่มีย่อหน้านี้ในเอกสาร"""
    t = S(tid, tpl, v)
    return '<p%s>%s</p>' % ((' class="%s"' % cls) if cls else '', t) if t.strip() else ''


def L(tpl, v=None):
    """ป้าย / หัวข้อในฟอร์มที่วาดด้วย ReportLab — จำกัดความยาวเพราะช่องมีขนาดตายตัว ; คืนข้อความธรรมดา"""
    v = v or {}
    return _fill(_pick(tpl.replace('\n', ' '), tpl, v, max(len(tpl) + 8, len(tpl) * 3 // 2)), v)
