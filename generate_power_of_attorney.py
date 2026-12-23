#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_power_of_attorney.py — หนังสือมอบอำนาจ (ทั่วไป) [2026-11-24]
══════════════════════════════════════════════════
POST /generate_power_of_attorney — ข้อมูลจาก GAS (_poaPayload_ ใน PoaDoc.js)

การตัดหน้า (ผู้ใช้สั่ง: ข้อน้อย / ข้อมากต้องตัดหน้าแบบมืออาชีพ):
  - ข้ออำนาจแต่ละข้อไม่ถูกตัดกลางข้อ (ข้อยาวเกินหนึ่งหน้าจึงแบ่งตามบรรทัด orphans/widows 3)
  - ข้อสุดท้าย + ข้อความปิดท้าย + ระยะเวลา + อากร + ช่องลงนาม อยู่หน้าเดียวกันเสมอ (ไม่มีหน้าที่มีแต่ลายเซ็น)
  - หัวกระดาษบริษัท / ลายน้ำทุกหน้า (merge_multi_page) · เลขที่ + หน้า x / y ทุกหน้า (build_css)
ช่องลงนาม = class เดียวกับหนังสือฝึกอบรม / ตักเตือน — ตรา+อากร / ผู้มอบ / ผู้รับมอบ / พยาน คนละแถว (_sign_table)
kind 'sub' (2026-12-01) = หนังสือมอบอำนาจช่วง: ผู้มอบ = ผู้รับมอบตามหนังสือเดิม (sub.docNumber / docDate / by) · ไม่มีตราบริษัท · ตอบ kind กลับให้ GAS ตรวจว่ารองรับ
ไม่มีภาพลายเซ็น (ลงนามด้วยมือ) ; stampKey = ตราบริษัทแทนวงกลม "ประทับตรา"
"""

import base64
import logging
from io import BytesIO
import re
from flask import request, jsonify
from pypdf import PdfReader
from doc_texts import S, P
from template_utils import html_to_pdf
from hr_doc_layout import esc as _esc, document, merge_multi_page, nowrap
from signature_stamp import validate_stamp_key, validate_signature_key, seal_html, signature_img_html

logger = logging.getLogger(__name__)

# แบบกระชับ: ใช้เมื่อแบบปกติเกิน 1 หน้า (บริการลองสร้างให้อัตโนมัติ — ไม่ย่อตัวอักษร ลดเฉพาะระยะห่าง)
_FIT_CSS = """
  .band     { margin-bottom: 3mm; }
  .poa-at   { margin-bottom: 2mm; }
  .cl-it    { margin-bottom: 0; }
  .cl-tab   { margin-bottom: 1mm; }
  table.sign { margin-top: 4mm; }
  table.sign tr:not(.poa-seal-row) > td { padding-top: 7.5mm; }   /* ยังเว้นที่ลงลายมือชื่อพอ (ปกติ 9.5mm) */
"""

_EXTRA_CSS = """
  .poa-at   { text-align: right; margin: 0 0 4mm; line-height: 1.6; }
  .cl       { page-break-inside: avoid; orphans: 3; widows: 3; }
  .tail     { page-break-inside: avoid; }
  .duty     { display: inline-block; vertical-align: middle; width: 30mm; min-height: 18mm; border: 0.8pt dashed #555; text-align: center;
              font-size: 11pt; line-height: 1.3; padding: 2.5mm 1mm; margin: 0 0 0 4mm; box-sizing: border-box; }
  .poa-seal { display: flex; justify-content: center; align-items: center; gap: 14mm; }
  .poa-seal .seal { margin: 0; }
  tr.poa-seal-row td { padding-top: 3mm; }
  .poa-seal .duty { margin: 0; }
  .poa-seal .stamp-img { margin: -11mm 0 -3mm; }   /* รูปตรามีขอบใสบน ~13mm ล่าง ~4mm (70mm กว้าง) — ไม่ให้กินที่จนช่องลงนามล้นหน้า */
  .clear    { clear: both; }
  .cl-blk   { page-break-inside: avoid; }
  .cl-tab   { border-collapse: collapse; margin: 0 0 2mm; font-variant-numeric: tabular-nums; }
  .cl-tab td { padding: 0 2mm 0 0; vertical-align: top; text-indent: 0; }
  .cl-tab td.amt { text-align: right; padding-right: 1.5mm; }
  .cl-it    { padding-left: 7mm; text-indent: -7mm; margin: 0 0 1mm; }
  .duty-side { position: absolute; margin: 0; }   /* ข้างช่องลงนามผู้มอบ ไม่กินที่ในแนวตั้ง (float ถูกวางเหนือช่องลงนาม) */
"""


_ITEM = re.compile(r'^(\d{1,2}\.|\(\d{1,2}\)|[ก-ฮ]\.)\s*(.+)$')
_BG_ROW = re.compile(r'^(.*?)\s*มูลค่า\s*([\d,]+(?:\.\d+)?)\s*บาท\s*$')


def _split_inline_list(text):
    """"… ดังนี้ 1. ก 2. ข" ในบรรทัดเดียว (ข้อมูลเก่า — ระบบเคยรวมบรรทัด) → ['… ดังนี้', '1. ก', '2. ข'] ; ต้องเรียง 1, 2, … อย่างน้อย 2 รายการ"""
    pos, k, start = [], 1, 0
    while True:
        m = re.compile(r'(?:^|\s)%d\.\s' % k).search(text, start)
        if not m:
            break
        p = m.start() + (1 if text[m.start()].isspace() else 0)
        pos.append(p)
        start, k = p + 2, k + 1
    if len(pos) < 2:
        return [text]
    cuts = pos + [len(text)]
    head = text[:pos[0]].strip()
    return ([head] if head else []) + [text[cuts[i]:cuts[i + 1]].strip() for i in range(len(pos))]


def _clause_html(i, c, single):
    """ข้ออำนาจ: บรรทัดแรก = ย่อหน้า ; บรรทัดถัดไป = รายการทีละบรรทัด (รายการ BG "… มูลค่า X บาท" ทุกบรรทัด → ตาราง ตัวเลขชิดขวาตรงกัน)
       ข้อเดียว = ย่อหน้าธรรมดา ไม่มี "ข้อ 1." (ผู้ใช้ปรับแบบนี้ 2026-12-08)"""
    lines = [x.strip() for x in str(c).split('\n') if x.strip()]
    if len(lines) == 1:
        lines = _split_inline_list(lines[0])
    head, items = lines[0], lines[1:]
    out = ('<p>%s</p>' % _esc(head)) if single else ('<p class="cl"><b>ข้อ %d.</b> %s</p>' % (i + 1, _esc(head)))
    its = [_ITEM.match(x) for x in items]
    rows = [m and _BG_ROW.match(m.group(2)) for m in its]
    if items and all(rows):
        out += '<table class="cl-tab">' + ''.join('<tr><td>%s</td><td>%s</td><td>มูลค่า</td><td class="amt">%s</td><td>บาท</td></tr>'
                                                  % (_esc(m.group(1)), _esc(r.group(1)), _esc(r.group(2))) for m, r in zip(its, rows)) + '</table>'
    else:
        out += ''.join('<div class="cl-it">%s</div>' % _esc(x) for x in items)
    return '<div class="cl-blk">%s</div>' % out


def _join(names, word):
    names = [n for n in names if n]
    if len(names) < 2:
        return ''.join(names)
    return ' '.join(names[:-1]) + ' ' + word + names[-1]


def _cell(c, colspan=1):
    if not c:
        return '<td%s></td>' % (' colspan="2"' if colspan == 2 else '')
    role, name = c[0], c[1]
    sig = c[2] if len(c) > 2 else ''   # รูปลายเซ็น (มาตรฐานเดียวกับหนังสือขอถอนหลักประกัน) — ปลายทับเส้นลงชื่อ
    side = c[3] if len(c) > 3 else ''  # กล่องอากรชิดซ้ายของแถว (ไม่ดันช่องลงชื่อออกจากกลาง)
    nm = '<div class="sg-name">(%s)</div>' % (_esc(name) if str(name or '').strip() else '<span class="bl"></span>')
    return ('<td%s>%s<div class="sg">%s<div class="sg-row"><span class="sg-pre">%s</span><span class="sg-line"></span></div>%s<div class="sg-role">%s</div></div></td>'
            % (' colspan="2"' if colspan == 2 else '', side, sig, S('ลงชื่อ', 'ลงชื่อ'), nm, S(role, role)))


def _sign_table(grantors, grantees, witnesses, seal_html):
    """ช่องลงนาม (ผู้ใช้กำหนด 2026-11-24) — class เดียวกับ hr_doc_layout.signatures
       แถว 1 ตราบริษัท + อากรแสตมป์ · แถว 2 ผู้มอบ (คนเดียว = กลาง, สองคน = คู่) · แถว 3 ผู้รับมอบ (กลาง) · แถว 4 พยานคู่กัน
       คนที่เหลือเศษจากการจับคู่อยู่กลางแถว"""
    def rows_of(cells):
        out = []
        for i in range(0, len(cells), 2):
            pair = cells[i:i + 2]
            out.append(_cell(pair[0]) + _cell(pair[1]) if len(pair) == 2 else _cell(pair[0], 2))
        return out
    rows = ['<td colspan="2"><div class="poa-seal">%s</div></td>' % seal_html] if seal_html else []
    rows += rows_of(grantors) + rows_of(grantees) + rows_of(witnesses)
    return '<table class="sign">' + ''.join('<tr%s>%s</tr>' % (' class="poa-seal-row"' if (i == 0 and seal_html) else '', r) for i, r in enumerate(rows)) + '</table>'


def _build_poa_html(d, fit=False):
    g = lambda k: str(d.get(k, '') or '').strip()
    co = g('companyName')
    grantors = [str(x).strip() for x in (d.get('grantors') or []) if str(x).strip()]
    grantees = [x for x in (d.get('grantees') or []) if isinstance(x, dict) and str(x.get('name', '')).strip()]
    clauses = [str(c).strip() for c in (d.get('clauses') or []) if str(c).strip()]
    witnesses = [str(w or '').strip() for w in (d.get('witnesses') or [])] + ['', '']

    def person(x):
        s = _esc(x.get('name', ''))
        if str(x.get('idCard', '')).strip():
            s += ' ' + S('person.id', 'ถือบัตรประจำตัวประชาชนเลขที่ {เลขบัตร}', {'เลขบัตร': _esc(x.get('idCard'))})
        if str(x.get('position', '')).strip():
            s += ' ' + S('person.pos', 'ตำแหน่ง {ตำแหน่ง}', {'ตำแหน่ง': _esc(x.get('position'))})
        a = str(x.get('address', '') or '').strip()
        if a:   # "99/1 ถนน…" / "เลขที่ 99/1 …" → อยู่บ้านเลขที่ 99/1 … ; อื่น ๆ → อยู่ที่ …
            s += ' ' + (S('person.home', 'อยู่บ้านเลขที่ {ที่อยู่}', {'ที่อยู่': _esc(re.sub(r'^(?:บ้าน)?เลขที่\s*', '', a))}) if re.match(r'^(?:(?:บ้าน)?เลขที่|\d)', a) else S('person.addr', 'อยู่ที่ {ที่อยู่}', {'ที่อยู่': _esc(a)}))
        return s

    # เลขบัตรผู้มอบ (ไม่บังคับ — หนังสือมอบอำนาจขอคืน BG ใช้) เรียงตามลำดับผู้มอบ
    gids = [str(v or '').strip() for v in (d.get('grantorIds') or [])]
    gr_txt = [_esc(n) + ((' ' + S('grantor.id', 'ผู้ถือบัตรประจำตัวประชาชนเลขที่ {เลขบัตร}', {'เลขบัตร': _esc(gids[i])})) if i < len(gids) and gids[i] else '') for i, n in enumerate(grantors)]

    sep = d.get('granteeMode') == 'separate' and len(grantees) > 1
    to_txt = _join([person(x) for x in grantees], 'หรือ' if sep else 'และ') + ((' ' + S('either', 'คนใดคนหนึ่ง')) if sep else ((' ' + S('together', 'ร่วมกัน')) if len(grantees) > 1 else ''))
    addr = g('companyAddress')
    # แบบที่ผู้ใช้ให้ 2026-12-09 — คงคำว่า "บริษัท" ไว้ด้วย เพราะข้อในคลังเดิม / ชุดขอคืน BG ใช้คำนี้ ; คง "โดย … กรรมการผู้มีอำนาจลงนาม" (นิติบุคคลแสดงเจตนาผ่านกรรมการ)
    val = {'บริษัท': nowrap(_esc(co)), 'เลขทะเบียน': nowrap(_esc(g('companyTaxId'))), 'ที่อยู่บริษัท': (('' if addr.startswith('เลขที่') else 'เลขที่') + ' ' + nowrap(_esc(addr))) if addr else '',
           'ผู้มอบอำนาจ': _join(gr_txt, g('grantorJoin') or 'และ'), 'ผู้รับมอบอำนาจ': to_txt}
    is_sub = d.get('kind') == 'sub'
    lb = 'ช่วง' if is_sub else ''          # คำต่อท้าย: หนังสือมอบอำนาจ(ช่วง) / ผู้มอบอำนาจ(ช่วง) / ผู้รับมอบอำนาจ(ช่วง)
    k = 'sub.' if is_sub else ''           # รหัสประโยค: มอบอำนาจช่วงใช้ถ้อยคำแยกจากมอบอำนาจ
    if is_sub:
        sub = d.get('sub') if isinstance(d.get('sub'), dict) else {}
        sg = lambda n: _esc(str(sub.get(n, '') or '').strip())
        val.update({'เลขที่หนังสือเดิม': sg('docNumber'), 'วันที่หนังสือเดิม': sg('docDate'), 'ผู้ลงนามเดิม': sg('by')})
        intro = P('sub.intro', 'โดยหนังสือฉบับนี้ ข้าพเจ้า {ผู้มอบอำนาจ} (“ผู้มอบอำนาจช่วง”) ในฐานะผู้รับมอบอำนาจของ {บริษัท} (“บริษัท”)' + (' สำนักงานใหญ่ตั้งอยู่{ที่อยู่บริษัท}' if addr else '')
                  + ' ตามหนังสือมอบอำนาจเลขที่ {เลขที่หนังสือเดิม} ลงวันที่ {วันที่หนังสือเดิม}' + (' ซึ่งลงนามโดย {ผู้ลงนามเดิม} กรรมการผู้มีอำนาจลงนาม' if sg('by') else '')
                  + ' ขอมอบอำนาจช่วงให้ {ผู้รับมอบอำนาจ} (“ผู้รับมอบอำนาจช่วง”) มีอำนาจในการกระทำหรือดำเนินการแทนภายในขอบเขตแห่งหนังสือมอบอำนาจดังกล่าว ดังต่อไปนี้', val)
    else:
        intro = P('intro', '{บริษัท} ซึ่งเป็นบริษัทที่จดทะเบียนตามกฎหมายไทย' + (' ทะเบียนนิติบุคคลเลขที่ {เลขทะเบียน}' if g('companyTaxId') else '') + (' มีสำนักงานใหญ่ตั้งอยู่{ที่อยู่บริษัท}' if addr else '')
                  + ' (ซึ่งต่อไปในหนังสือนี้เรียกว่า “ผู้มอบอำนาจ” หรือ “บริษัท”) โดย {ผู้มอบอำนาจ} กรรมการผู้มีอำนาจลงนาม ขอมอบอำนาจให้ {ผู้รับมอบอำนาจ} (ซึ่งต่อไปในหนังสือนี้เรียกว่า “ผู้รับมอบอำนาจ”) '
                  'เป็นผู้มีอำนาจกระทำการแทนผู้มอบอำนาจเพื่อประโยชน์ของผู้มอบอำนาจได้โดยสมบูรณ์ในกิจการดังต่อไปนี้', val)
    until = g('until') or ('revoked' if d.get('untilRevoked') else '')
    since = 'หนังสือมอบอำนาจ%sฉบับนี้ให้มีผลใช้บังคับตั้งแต่วันที่ {วันที่เริ่ม}' % lb
    pv = {'วันที่เริ่ม': _esc(g('periodFrom') or g('docDate')), 'วันที่สิ้นสุด': _esc(g('periodTo')) or '..................'}
    if until == 'revoked':
        period = S(k + 'period.revoked', since + ' จนกว่า%sจะเพิกถอนเป็นหนังสือ' % ('ผู้มอบอำนาจช่วง' if is_sub else 'บริษัท'), pv)
    elif until == 'position':
        period = S(k + 'period.position', since + ' จนกว่าผู้รับมอบอำนาจ%sจะพ้นจากตำแหน่งที่ระบุไว้ข้างต้น ไม่ว่าด้วยเหตุใด' % lb, pv)
    elif until == 'employment':
        period = S(k + 'period.employment', since + ' จนกว่าผู้รับมอบอำนาจ%sจะพ้นจากการเป็นลูกจ้างของบริษัท ไม่ว่าด้วยเหตุใด' % lb, pv)
    elif g('periodFrom') or g('periodTo'):
        period = S(k + 'period.dates', since + ' เป็นต้นไป จนถึงวันที่ {วันที่สิ้นสุด}', pv)
    else:
        period = S(k + 'period.signed', 'หนังสือมอบอำนาจ%sฉบับนี้ให้มีผลใช้บังคับตั้งแต่วันที่ลงนามในหนังสือฉบับนี้' % lb)
    if is_sub:
        period += ' ' + S('sub.limit', 'ทั้งนี้ ไม่เกินระยะเวลาและขอบเขตแห่งหนังสือมอบอำนาจที่อ้างถึงข้างต้น')

    no_period = bool(d.get('noPeriod'))   # ผู้ใช้เลือกไม่ใส่ระยะเวลา: ต่อ "จึงได้ลงลายมือชื่อ…" ท้ายย่อหน้าบรรดาการกระทำ
    has_sub = not is_sub and any(re.search('อำนาจช่วง|ตัวแทนช่วง', c) for c in clauses)
    acts_p = S(k + ('acts.sub' if has_sub else 'acts'), 'บรรดาการกระทำใด ๆ ที่ผู้รับมอบอำนาจ%s%sได้กระทำหรือจัดให้กระทำไปภายในขอบเขตแห่งหนังสือมอบอำนาจ%sฉบับนี้ ผู้มอบอำนาจ%sขอยืนยันรับรองและให้สัตยาบัน และให้มีผลผูกพันผู้มอบอำนาจ%sทุกประการ'
               % (lb, ' และ/หรือผู้รับมอบอำนาจช่วง' if has_sub else '', lb, lb, lb))
    sign = S(k + 'sign', 'เพื่อเป็นหลักฐาน จึงได้ลงลายมือชื่อ%sไว้เป็นสำคัญต่อหน้าพยาน' % ('' if is_sub else 'และประทับตราสำคัญ'))
    # ข้อที่ต้องได้รับความเห็นชอบก่อน (GAS ส่งเลขข้อที่มีจริง เรียงแล้ว) — ข้อติดกัน 3+ = "ข้อ ก ถึงข้อ ข"
    ap = [int(x) for x in (d.get('approval') or []) if str(x).isdigit() and 1 <= int(x) <= len(clauses)]
    if len(clauses) == 1 or not ap:
        ref = ''
    elif len(ap) > 2 and ap == list(range(ap[0], ap[-1] + 1)):
        ref = 'ข้อ %d ถึงข้อ %d' % (ap[0], ap[-1])
    else:
        ref = _join(['ข้อ %d' % k for k in ap], 'และ')
    appr_p = P(k + ('approval' if ref else 'approval.all'), 'ทั้งนี้ การดำเนินการ%sข้างต้นโดยผู้รับมอบอำนาจ%s จะต้องได้รับความเห็นชอบจากผู้มอบอำนาจ%sก่อน และต้องเป็นไปตามกฎ ระเบียบ นโยบาย แนวปฏิบัติ และเงื่อนไขต่าง ๆ ของผู้มอบอำนาจ%s'
               % ('ตาม{ข้อที่ต้องขอความเห็นชอบ} ' if ref else '', lb, lb, lb), {'ข้อที่ต้องขอความเห็นชอบ': ref}) if ap else ''
    cl_html = [_clause_html(i, c, len(clauses) == 1) for i, c in enumerate(clauses)]
    sk = None if is_sub else (g('stampKey') or None)   # ผู้มอบอำนาจช่วงลงนามในฐานะตัวแทน — ไม่ประทับตราบริษัท
    if sk:
        ok, err = validate_stamp_key(sk)
        if not ok:
            logger.warning('poa stamp_key: %s', err)
            sk = None
    seal = '' if is_sub else seal_html(sk)   # ตรา (มาตรฐานเดียวทั้งระบบ) หรือวงกลม "ประทับตราบริษัท"
    sgk = g('signatureKey') or None            # GAS ตรวจแล้วว่าผู้มอบอำนาจคนแรกเป็นเจ้าของลายเซ็น และผู้สร้างเป็น Admin
    sig_first = signature_img_html(sgk) if sgk and validate_signature_key(sgk)[0] else ''
    duty = g('stampDuty')
    duty_html = ('<div class="duty">%s</div>' % S('duty', 'ปิดอากรแสตมป์\n{ค่าอากร} บาท', {'ค่าอากร': _esc(duty)})) if duty else ''
    side = duty_html.replace('class="duty"', 'class="duty duty-side"', 1) if (duty_html and not seal and len(grantors) == 1) else ''   # ไม่มีตรา + ผู้มอบคนเดียว (ช่องกลาง เหลือที่ซ้าย): อากรอยู่ข้างช่องผู้มอบ ไม่เสียทั้งแถว ; สองคน = แถวของตัวเอง (กันทับช่องลงชื่อ)
    sig = _sign_table([('ผู้มอบอำนาจช่วง' if is_sub else 'กรรมการผู้มีอำนาจ (ผู้มอบอำนาจ)', n, sig_first if i == 0 else '', side if i == 0 else '') for i, n in enumerate(grantors)], [('ผู้รับมอบอำนาจ' + lb, x.get('name', '')) for x in grantees],
                      [('พยาน', witnesses[0]), ('พยาน', witnesses[1])], '' if side else seal + duty_html)

    body = ('<div class="poa-at">%s<br>%s</div>' % (S('at', 'ทำที่ {สถานที่}', {'สถานที่': _esc(g('writtenAt') or co)}), S('date', 'วันที่ {วันที่หนังสือ}', {'วันที่หนังสือ': _esc(g('docDate')) or '..................'}))
            + intro
            + '\n'.join(cl_html)
            + appr_p
            # ย่อหน้าสุดท้าย + ช่องลงนามอยู่หน้าเดียวกัน (.tail) ; ย่อหน้าก่อนหน้าไหลอยู่หน้าเดิมได้ — ไม่ยกท้ายทั้งก้อนจนหน้าแรกว่างครึ่งหน้า
            + ('' if no_period else '<p>%s</p>' % acts_p)
            + '<div class="tail"><p>%s</p>' % (acts_p + ' ' + sign if no_period else period + ' ' + sign)
            + sig + '</div>')
    return document('หนังสือมอบอำนาจ' + lb, body, g('docNumber'), compact=fit).replace('</style></head>', _EXTRA_CSS + (_FIT_CSS if fit else '') + '</style></head>', 1)


def register_power_of_attorney_routes(app):
    @app.route('/generate_power_of_attorney', methods=['POST'])
    def api_generate_power_of_attorney():
        try:
            from app import _check_key, _safe_error
            err = _check_key()
            if err:
                return err
            data = request.get_json()
            if not data:
                return jsonify({'success': False, 'message': 'No JSON body'}), 400
            if not (data.get('grantors') and data.get('grantees') and data.get('clauses')):
                return jsonify({'success': False, 'message': 'ข้อมูลผู้มอบ / ผู้รับ / ข้ออำนาจไม่ครบ'}), 400
            if data.get('kind') == 'sub' and not (isinstance(data.get('sub'), dict) and data['sub'].get('docNumber') and data['sub'].get('docDate')):
                return jsonify({'success': False, 'message': 'มอบอำนาจช่วงต้องมีเลขที่และวันที่ของหนังสือมอบอำนาจเดิม'}), 400
            raw = html_to_pdf(_build_poa_html(data))
            pages = len(PdfReader(BytesIO(raw)).pages)
            if pages > 1:   # เกิน 1 หน้า → ลองแบบกระชับ ใช้เมื่อได้หน้าน้อยลง
                tight = html_to_pdf(_build_poa_html(data, fit=True))
                tp = len(PdfReader(BytesIO(tight)).pages)
                if tp < pages:
                    raw, pages = tight, tp
            pdf_bytes = merge_multi_page(raw, data.get('entityKey', ''))
            name = str((data.get('grantees') or [{}])[0].get('name', '') or 'poa')[:30]
            safe = ''.join(ch for ch in name if ch.isalnum() or ch in '_- ' or '฀' <= ch <= '๿').strip() or 'poa'
            return jsonify({'success': True, 'pdfBase64': base64.b64encode(pdf_bytes).decode('utf-8'),
                            'fileName': 'หนังสือมอบอำนาจ%s_%s.pdf' % ('ช่วง' if data.get('kind') == 'sub' else '', safe), 'pages': pages,
                            'kind': 'sub' if data.get('kind') == 'sub' else 'general'})
        except Exception as e:
            logger.error('generate_power_of_attorney error: %s', e)
            from app import _safe_error
            return jsonify(_safe_error(e, 'generate_power_of_attorney')), 500
