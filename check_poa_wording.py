#!/usr/bin/env python3
"""ตรวจถ้อยคำหนังสือมอบอำนาจ (แบบที่ผู้ใช้ให้ 2026-12-09): ประโยคเปิด · ให้สัตยาบัน · ระยะเวลา 4 แบบ · ข้อที่ต้องได้รับความเห็นชอบ · มอบอำนาจช่วง
รัน: python3 check_poa_wording.py   — ผ่าน = exit 0 (ไม่สร้าง PDF)"""
import html, re
import hr_doc_layout
hr_doc_layout._justify_blocks = lambda x: x   # ตรวจถ้อยคำ ไม่ใช่การจัดบรรทัด
from generate_power_of_attorney import _build_poa_html as B

base = dict(companyName='บริษัท ก จำกัด', grantors=['นาย ก'], grantees=[{'name': 'นาย ข', 'address': 'เลขที่ 5 ถนน ค', 'position': 'ผู้จัดการ'}], clauses=['x', 'y', 'z', 'w'], docDate='1 มกราคม พ.ศ.2570')


def T(**k):
    h = B(dict(base, **k))
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h[h.find('<body'):])))


t = T(untilRevoked=True)   # ข้อมูลเก่า (untilRevoked) ยังได้ประโยคเดิม
assert 'จนกว่าบริษัทจะเพิกถอนเป็นหนังสือ' in t and 'อยู่บ้านเลขที่ 5 ถนน ค' in t and 'ทะเบียนนิติบุคคล' not in t
assert '“ผู้มอบอำนาจ” หรือ “บริษัท”) โดย นาย ก กรรมการผู้มีอำนาจลงนาม' in t and 'ขอยืนยันรับรองและให้สัตยาบัน' in t
assert 'ทะเบียนนิติบุคคลเลขที่ 0105' in T(companyTaxId='0105')
assert 'จนกว่าผู้รับมอบอำนาจจะพ้นจากตำแหน่งที่ระบุไว้ข้างต้น' in T(until='position')
assert 'พ้นจากการเป็นลูกจ้างของบริษัท' in T(until='employment')
assert 'เป็นต้นไป จนถึงวันที่ 5 มกราคม' in T(periodTo='5 มกราคม')
assert 'ตามข้อ 2 ถึงข้อ 4 ข้างต้น' in T(approval=[2, 3, 4]) and 'ตามข้อ 1 และข้อ 3 ข้างต้น' in T(approval=[1, 3]) and 'ตามข้อ 2 ข้างต้น' in T(approval=[2])
assert 'ความเห็นชอบ' not in T(approval=[9]) and 'ความเห็นชอบ' not in T()
assert 'การดำเนินการข้างต้นโดยผู้รับมอบอำนาจ' in T(clauses=['x'], approval=[1])
assert 'และ/หรือผู้รับมอบอำนาจช่วง' in T(clauses=['ให้มอบอำนาจช่วงได้']) and 'และ/หรือผู้รับ' not in T()
s = T(kind='sub', sub={'docNumber': 'A1', 'docDate': '1 ม.ค.'}, until='revoked')
assert 'จนกว่าผู้มอบอำนาจช่วงจะเพิกถอน' in s and 'ผู้มอบอำนาจช่วงขอยืนยันรับรองและให้สัตยาบัน' in s and 'ลงลายมือชื่อไว้เป็นสำคัญต่อหน้าพยาน' in s
n = T(noPeriod=True)
assert 'มีผลใช้บังคับ' not in n and 'ทุกประการ เพื่อเป็นหลักฐาน' in n
assert 'อยู่ที่ หมู่บ้าน' in T(grantees=[{'name': 'ข', 'address': 'หมู่บ้าน ก'}])
print('POA wording OK')
