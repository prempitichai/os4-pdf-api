#!/usr/bin/env python3
"""ตรวจตั้งค่าหน้ากระดาษ (page_layout.py) — รัน: python3 check_page_layout.py ; ผ่าน = exit 0 (ไม่ใช้ flask / ไม่สร้าง PDF)"""
import json
import doc_texts as D
import page_layout as L


def on(path, lay=None, doc='', **more):
    k = doc or {'/generate_general_letter': 'letter', '/generate_bg_withdraw': 'bgw'}.get(path, '')
    D.begin(path, dict({'textDoc': doc, 'texts': {k + '.@layout': json.dumps(lay)} if lay is not None else {}}, **more))


on('/generate_general_letter')
assert L.css() == '' and L.values() == {}                          # ไม่ตั้ง = CSS เดิม
on('/generate_general_letter', {'top': 32, 'title': 'center', 'size': 14, 'xx': 1, 'date': 'bad', 'line': 5, 'left': True})
assert L.css() == '', L.css()                                      # เท่าค่าเดิม / ไม่รู้จัก / ชนิดผิด = ไม่มีผล
on('/generate_general_letter', {'top': 99, 'left': 1, 'size': 15.5})
assert L.values() == {'top': 60, 'left': 15, 'size': 15.5} and '@page { margin: 60mm 20mm 25mm 15mm; }' in L.css()   # บีบเข้าช่วง
for bad in ('พัง', '[1]', '"x"', 'null', '{"top":1e999}', '{"top":NaN}'):
    D.begin('/generate_general_letter', {'texts': {'letter.@layout': bad}}); L.css()                                 # JSON ผิดรูปไม่ล้ม
on('/generate_general_letter', {'sign': 'left'}, textList=True)
assert L.choose('sign', ('right', 'left')) == 'left'
L.listing()
e = [x for x in D.listed() if x['id'] == 'letter.@layout'][0]
assert e['d'] == '{}' and [k['o'] for k in e['k'] if k['k'] == 'sign'] == [['left', 'right']]
on('/generate_meeting_minutes', {'date': 'left', 'title': 'left'}, 'wc')
assert L.values() == {'date': 'left'}                              # รายการที่เอกสารนั้นไม่มี = ข้าม
for doc in L._DOCS:                                                # ทุกเอกสาร × ทุกตัวเลือก ต้องสร้าง CSS ได้
    D.begin('/generate_meeting_minutes', {'textDoc': doc}); D._st.lay = doc
    for k, d, o in L.spec():
        for v in (o if isinstance(d, str) else (o[0], o[1])):
            D._st.texts = {doc + '.@layout': json.dumps({k: v})}
            assert bool(L.css()) == (v != d and k != 'fit') or k in ('sign', 'fit'), (doc, k, v, L.css())
on('/generate', {'left': 30}); assert L.spec() == [] and L.css() == ''   # อ.ส.4 ตั้งไม่ได้
assert L.line_align('[กลาง] ก') == ('ac', 'ก') and L.line_align('ก [ขวา] ข') == ('lr', ('ก', 'ข')) and L.line_align('[ระบุ] ก') == ('', '[ระบุ] ก')
print('page_layout OK')
