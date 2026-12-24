#!/usr/bin/env python3
"""ตรวจตารางรายการของใบสั่งงาน Messenger: ชื่อยาวแสดงครบหลายบรรทัด · รายการที่เกินตารางไปหน้าต่อครบทุกรายการ
รัน: python3 check_messenger.py   — ผ่าน = exit 0"""
import sys
from io import BytesIO
from pypdf import PdfReader
from generate_messenger import generate_messenger_pdf

LONG = 'สัญญาจ้างบำรุงรักษาระบบคอมพิวเตอร์และอุปกรณ์เครือข่ายพร้อมซอฟต์แวร์สำหรับศูนย์ข้อมูลสำรองประจำปีงบประมาณ 2570 ระยะที่ '
flat = lambda s: ''.join(s.split())
bad = 0


def check(name, job, ret, pages):
    global bad
    pdf = PdfReader(BytesIO(generate_messenger_pdf({'jobDetail': '\n'.join(job), 'returnItems': '\n'.join(ret)})))
    text = flat(''.join(p.extract_text() for p in pdf.pages))
    lost = [x for x in job + ret if text.count(flat(x)) != 1]
    ok = not lost and '…' not in text and len(pdf.pages) == pages
    bad += not ok
    print(f"{'✓' if ok else '✗'} {name} — {len(pdf.pages)} หน้า" + (f' · หาย/ซ้ำ {len(lost)}: {lost[0][:60]}' if lost else ''))


item = lambda pre, n, base=LONG: [f'{pre}{base}{i:02d}ก' for i in range(1, n + 1)]
check('ชื่อสั้น', item('ส่ง', 3, 'สำเนาสัญญา '), item('คืน', 2, 'ใบเสร็จ '), 1)
check('ชื่อยาว 4 + นำกลับ 2', item('ส่ง', 4), item('คืน', 2), 1)
check('ชื่อยาวเกินตารางหน้าแรก', item('ส่ง', 14), item('คืน', 6), 2)
check('ชื่อยาวหลายหน้า', item('ส่ง', 45), item('คืน', 25), 5)
check('รายการเดียวยาวกว่าตารางนำกลับ', item('ส่ง', 1), item('คืน', 2, LONG * 5), 2)
sys.exit(1 if bad else 0)
