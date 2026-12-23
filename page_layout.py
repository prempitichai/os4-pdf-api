#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
page_layout.py — ตั้งค่าหน้ากระดาษของเอกสารที่เป็นข้อความไหลต่อเนื่อง (ปุ่ม "📐 หน้ากระดาษ" ใน CONTRACT Tracker)
════════════════════════════════════════════════════════════════════════════════
ชุดเดียวสำหรับทุกเอกสาร ใส่ที่จุดเดียวคือ template_utils.html_to_pdf() — ตัวสร้างเอกสารแต่ละชนิดไม่ต้องรู้เรื่องนี้
  • ค่ามากับคำขอในช่องเดียวกับประโยคที่แก้ (doc_texts): texts["<เอกสาร>.@layout"] = JSON {ชื่อ: ค่า} เฉพาะที่ต่างจากค่าเดิม
    ไม่ส่ง = CSS เดิมทุกตัวอักษร ; ค่าที่ไม่รู้จัก / เกินช่วง ถูกตัดหรือบีบเข้าช่วงที่นี่
  • ตัวอย่างบนหน้าจอ (textList) ได้รายการที่ตั้งได้ของเอกสารฉบับนั้นกลับไปด้วย — หน้าเว็บจึงไม่มีทะเบียนแยก
  • ฟอร์มที่วาดตำแหน่งตายตัว (อ.ส.4 · ขอ LG · เบิกเงินสดย่อย · Messenger · ใบส่งคืน BG · ใบขอเอกสาร) ไม่อยู่ในชุดนี้
"""
import json
import re

import doc_texts

SIDE = ('left', 'center', 'right')
_LINE = {'tight': 0.93, 'normal': 1, 'loose': 1.15, 'wide': 1.5}      # × ระยะบรรทัดเดิม
_GAP = {'tight': -0.6, 'normal': 0, 'loose': 2, 'wide': 4}            # + มม. หลังย่อหน้า (tight = เหลือ 40%)
_INDENT = {'no': 0, 'yes': None, 'deep': 25}                          # มม.
# ขอบบน / ล่างต่ำสุด = ค่าเดิม : พ้นโลโก้และแถบที่อยู่ของหัวกระดาษทุกบริษัท (วัดได้ถึง 26.1 / 23.3 มม.)
_BASE = [('size', 14, (12, 16)), ('line', 'normal', tuple(_LINE)), ('gap', 'normal', tuple(_GAP)), ('body', 'justify', ('justify', 'left')),
         ('indent', 'yes', tuple(_INDENT)), ('top', 30, (30, 60)), ('bottom', 25, (25, 50)), ('left', 25, (15, 40)), ('right', 20, (15, 40)),
         ('fit', 'no', ('no', 'yes'))]
_T, _H = ('title', 'center', SIDE), ('head', 'left', SIDE)
_NO, _DATE, _SIGN = ('no', 'left', SIDE), ('date', 'right', SIDE), ('sign', 'right', SIDE)
# เอกสาร → (ชุด CSS, รายการจัดวางที่มีในเอกสารนั้น)
_DOCS = {
    'letter': ('L', [_T, _NO, _DATE, _H, _SIGN]), 'bgw': ('L', [_T, _NO, _DATE, _SIGN]),
    'poa': ('H', [_T, _DATE]), 'warn': ('H', [_T, _H]), 'train': ('H', [_T, _H]),
    'memo': ('M', [_T, _DATE, _H, _SIGN]), 'renewal': ('M', [('no', 'right', SIDE), _H, _SIGN]), 'wc': ('M', [_DATE, _SIGN]),
    'policy': ('M', [_T, _H, _SIGN]), 'minutes': ('M', [_T, _H]),
}
_SEL = {   # ตัวเลือก CSS ของแต่ละชุด: L = template_utils.build_css · H = hr_doc_layout · M = generate_meeting_minutes
    'L': {'title': '.title', 'no': '.doc-number', 'date': '.written-at', 'head': '.para.h', 'body': '.para', 'gap': ('.para', 3), 'indent': '.para'},
    'H': {'title': '.band', 'date': '.poa-at', 'head': '.sec', 'body': 'p, .cl, .sub', 'gap': ('p, .cl, .sub', 2.4), 'indent': 'p'},
    'M': {'title': 'h1', 'no': 'div.n', 'date': 'div.n', 'head': 'h2, .ag .t', 'body': '.jt', 'gap': ('.jt', 1.2),
          'indent': '.ind:not(.c1):not(.c2):not(.c3):not(.it)'},
}
_HANG = {'c1': (9, 9), 'c2': (19, 11), 'c3': (31, 13), 'it': (27, 8)}   # เลขแขวน (padding, ถอยกลับ) มม. ที่ 14 pt


def _doc():
    return getattr(doc_texts._st, 'lay', '')


def spec():
    """[(ชื่อ, ค่าเดิม, ตัวเลือก | (ต่ำสุด, สูงสุด))] ของเอกสารในคำขอนี้"""
    fam, own = _DOCS.get(_doc(), ('', None))
    if own is None:
        return []
    base = [('top', 32, (30, 60)) if (fam == 'L' and k == 'top') else (k, d, o) for k, d, o in _BASE]
    only = getattr(doc_texts._st, 'only', {})
    return [(k, d, tuple(x for x in o if x in only[k]) if k in only else o) for k, d, o in own + base]


def values():
    """ค่าที่ตั้งไว้ เฉพาะที่ใช้ได้และต่างจากค่าเดิม"""
    try:
        raw = json.loads(getattr(doc_texts._st, 'texts', {}).get(_doc() + '.@layout') or '{}')
    except ValueError:
        raw = {}
    out = {}
    for k, d, o in spec() if isinstance(raw, dict) else []:
        x = raw.get(k)
        if isinstance(d, int):
            if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x:
                x = round(min(o[1], max(o[0], x)), 1)
                if x != d:
                    out[k] = x
        elif isinstance(x, str) and x in o and x != d:
            out[k] = x
    return out


def choose(key, allow):
    """เอกสารฉบับนี้จัด key ได้เฉพาะบางแบบ (เช่น ช่องลงนามที่มีรูปตรา) → คืนค่าที่ใช้"""
    doc_texts._st.only = dict(getattr(doc_texts._st, 'only', {}), **{key: allow})
    return values().get(key, allow[0])


def listing():
    """รายการที่ตั้งได้ → หน้าเว็บ (เฉพาะตัวอย่าง)"""
    used, sp = getattr(doc_texts._st, 'used', None), spec()
    if used is not None and sp:
        k = _doc() + '.@layout'
        used[k] = {'id': k, 'd': '{}', 'v': {}, 'k': [{'k': n, 'd': d, 'o': list(o)} for n, d, o in sp]}


def css(extra=None):
    """CSS ต่อท้ายชุดเดิม — มีเฉพาะรายการที่ผู้ใช้ตั้ง"""
    v = dict(values(), **(extra or {}))
    if not v:
        return ''
    fam = _DOCS[_doc()][0]
    sel, out = _SEL[fam], []
    add = lambda s, r: out.append('%s { %s }' % (s, r))
    m = [v.get(k, d) for k, d, _ in spec() if k in ('top', 'bottom', 'left', 'right')]
    if any(k in v for k in ('top', 'bottom', 'left', 'right')):
        add('@page', 'margin: %smm %smm %smm %smm;' % (m[0], m[3], m[1], m[2]))
    if 'size' in v:
        n, r = v['size'], max(1, v['size'] / 14)
        add('body, table', 'font-size: %spt;' % n)
        add(sel.get('title', 'h1'), 'font-size: %spt;' % (n + 2))
        if fam == 'M':
            add('h2', 'font-size: %spt;' % n)
        if fam == 'H':   # ตารางช่องข้อมูลกำหนดความกว้างป้ายเป็น มม. ที่ 14 pt — ใหญ่กว่านี้ป้ายทับค่า
            add('table.fgrid', 'font-size: %spt;' % min(n, 14))
        else:
            for c, (pad, back) in _HANG.items():
                add(('.para.' if fam == 'L' else '.') + c, 'padding-left: %.1fmm; text-indent: -%.1fmm;' % (pad * r, back * r))
    if 'line' in v:
        add('body', 'line-height: %.3f;' % (18 / 14 * _LINE[v['line']]))
    if 'gap' in v:
        s, base = sel['gap']
        add(s, 'margin-bottom: %.2fmm;' % (base * 0.4 if v['gap'] == 'tight' else base + _GAP[v['gap']]))
    for k in ('title', 'no', 'date', 'head'):
        if k in v:
            add(sel[k], 'text-align: %s;' % v[k])
    if v.get('body') == 'left':
        add(sel['body'], 'text-align: left;')
    if 'indent' in v:
        add(sel['indent'], 'text-indent: %dmm;' % _INDENT[v['indent']])
    if 'sign' in v and fam == 'L':
        add('.closing-area', 'align-items: %s;' % {'left': 'flex-start', 'center': 'center'}[v['sign']])
    if 'sign' in v and fam == 'M':
        add('.sig:not(.al):not(.ac):not(.ar) > div', {'left': 'margin-left: 0; margin-right: 45%;', 'center': 'margin-left: 22.5%; margin-right: 22.5%;'}[v['sign']])
    return '\n'.join(out)


def fit_css(pages):
    """"ย่อให้หน้าน้อยลง": CSS ที่แน่นขึ้นทีละขั้น (ลองเฉพาะ 2–3 หน้า — เอกสารยาวใช้เวลาสร้างนานและลดได้ไม่ถึงหน้า)"""
    v = values()
    if v.get('fit') != 'yes' or not 1 < pages <= 3:
        return
    tight = {'line': 'tight', 'gap': 'tight'}
    yield css(tight)
    if v.get('size', 14) > 12:
        yield css(dict(tight, size=v.get('size', 14) - 1))


# ── จัดตำแหน่งเฉพาะบรรทัด (หนังสือทั่วไป) — กติกาเดียวกับ GAS _policyDocHtml_ ──
_ALIGN = re.compile(r'^\s*\[(ซ้าย|กลาง|ขวา)\]\s*(.*)$')
_SPLIT = re.compile(r'^(.*?\S)\s*\[ขวา\]\s*(\S.*)$')


def line_align(text):
    """'[กลาง] …' → ('ac', ข้อความ) ; 'ก [ขวา] ข' → ('lr', (ก, ข)) ; บรรทัดธรรมดา → ('', text)"""
    m = _ALIGN.match(text)
    if m:
        return {'ซ้าย': 'al', 'กลาง': 'ac', 'ขวา': 'ar'}[m.group(1)], m.group(2)
    m = _SPLIT.match(text)
    return ('lr', m.groups()) if m else ('', text)
