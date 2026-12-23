#!/usr/bin/env python3
"""ตรวจตัวกลางประโยคที่ผู้ใช้แก้ได้ (doc_texts.py) — รัน: python3 check_doc_texts.py ; ผ่าน = exit 0 (ไม่ใช้ flask / ไม่สร้าง PDF)"""
import doc_texts as D
S, P, L = D.S, D.P, D.L

D.begin('/generate_bg_withdraw', {'textList': True, 'texts': {
    'bgw.p1': 'ถึง {คู่สัญญา} <script>&\n**เน้น** __ขีด__ {ไม่มีช่องนี้} ____', 'bgw.gone': '', 'poa.p1': 'ของเอกสารอื่น', 'bgw.bad': 5, 'bgw.ผู้อนุมัติ': 'ย' * 99}})
t = S('p1', 'เดิม {คู่สัญญา}', {'คู่สัญญา': '<span class="nw">บริษัท &amp; ก</span>'})
assert t == 'ถึง <span class="nw">บริษัท &amp; ก</span> &lt;script&gt;&amp;<br><b>เน้น</b> <b class="ul">ขีด</b> {ไม่มีช่องนี้} ____', t   # escape ข้อความผู้ใช้ ; ค่าเติมหลังสุด ; ช่องที่ไม่รู้จักคงไว้
assert P('gone', 'เดิม') == '' and P('p9', 'ก', cls='cl') == '<p class="cl">ก</p>'   # ลบจนว่าง = ไม่มีย่อหน้า
assert S('bad', 'เดิม') == 'เดิม'                                # ชนิดข้อมูลผิด = ใช้ข้อความเดิม
assert L('ผู้อนุมัติ') == 'ย' * 18                                # ป้ายในฟอร์มตารางจำกัดความยาว
S('p1', 'เดิม {คู่สัญญา}', {'คู่สัญญา': 'ซ้ำ'})
used = {x['id']: x for x in D.listed()}
assert used['bgw.p1'] == {'id': 'bgw.p1', 'd': 'เดิม {คู่สัญญา}', 'v': {'คู่สัญญา': 'บริษัท & ก'}} and used['bgw.ผู้อนุมัติ']['m'] == 18
D.begin('/generate_bg_withdraw', {})                             # คำขอถัดไปไม่เห็นของคำขอก่อน
assert S('p1', 'เดิม') == 'เดิม' and D.listed() == []
D.begin('/generate', {'textList': True, 'texts': {'.p1': 'x'}})  # อ.ส.4 แก้ประโยคไม่ได้
S('p1', 'เดิม'); assert D.listed() == []
print('doc_texts OK')
