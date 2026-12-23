#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# VERSION: v11-blanks-seal
"""
generate_training_agreement.py — สัญญาเข้าศึกษา / ฝึกอบรม / สอบ
═══════════════════════════════════════════════════════════════════

★ v11 (2026-11-18): ค่าที่ยังไม่กรอก (วันที่ / ค่าใช้จ่าย / หลักสูตร / ชื่อผู้ลงนาม) = เส้นประให้เขียนเอง ;
  แผนก / เลขประจำตัวประชาชน / อายุ มีที่เขียนพอ ; ที่อยู่ว่าง = 2 บรรทัด ; ที่ประทับตราบริษัทข้างช่องลงนามของบริษัท

★ v10 (2026-10): TH Sarabun New 14 (ขนาดแบบ Word) + ไม่มีเส้นกรอบ — กำหนดที่ hr_doc_layout / template_utils

★ v9 (2026-10): จัดหน้าใหม่ด้วย hr_doc_layout
  - ข้อความไม่ชิดเส้นกรอบ (เดิมระยะขอบในกรอบถูกกฎ CSS อื่นทับเป็น 0)
  - ไม่บังคับขึ้นหน้า 2 ก่อนข้อ 7 — กรอบไหลต่อเนื่อง ข้อสัญญาไม่ถูกบีบจนชิดแถบท้ายกระดาษ
  - เลขที่หนังสือ + หน้า x / y ทุกหน้า, ช่องลงนามไม่มีเส้นตาราง
  - ถ้อยคำของสัญญาคงเดิมทุกตัวอักษร

★ S48.5 v8 (2026-04-27): _fmt_money() + รหัสพนักงาน
"""

import base64
import logging
from flask import request, jsonify
from doc_texts import P, S
from template_utils import html_to_pdf
from hr_doc_layout import (
    esc as _esc, blank, document, fields, nowrap, hr_signatures, field_grid, emp_row_name, emp_row_job, emp_row_wide, merge_multi_page
)

logger = logging.getLogger(__name__)

def _fmt_money(v):
    """
    Format ตัวเลขเงิน → "1,234,567.89" (มี comma คั่นพัน + 2 ทศนิยม)

    Examples:
        _fmt_money("3177.57")    → "3,177.57"
        _fmt_money(1234567.89)   → "1,234,567.89"
        _fmt_money("3,177.57")   → "3,177.57"  (handle existing commas)
        _fmt_money("")           → ""
        _fmt_money(None)         → ""
        _fmt_money("abc")        → "abc"  (defensive — return ค่าเดิม ไม่แตก PDF)
    """
    if v is None or v == '':
        return ''
    try:
        clean = str(v).replace(',', '').strip()
        if not clean:
            return ''
        n = float(clean)
        if n == 0:
            return ''
        return f"{n:,.2f}"
    except (ValueError, TypeError):
        return str(v)


# ══════════════════════════════════════════════════════════════════════
# HTML BUILDER
# ══════════════════════════════════════════════════════════════════════

def _build_training_html(data):
    """
    Build complete HTML สำหรับ Training Agreement PDF

    Args:
        data: dict จาก request.get_json() — มี keys ตาม payload จาก GAS
              (entityKey, docNumber, companyName, employeeName, employeeCode,
               employeeIdCard, courseName, trainingCost, trainingCostText, ฯลฯ)
    """
    e = _esc
    g = lambda k: str(data.get(k, '') or '').strip()

    company, company_addr = nowrap(g('companyName')), nowrap(g('companyAddress'))
    emp_name = g('employeeName')
    # ค่าที่ยังไม่กรอกตอนสร้าง → เส้นประให้เขียนเองภายหลัง (v11)
    t_date, t_month, t_year = blank(g('trainingDate'), '12mm'), blank(g('trainingMonth'), '26mm'), blank(g('trainingYear'), '14mm')
    t_cost     = blank(_fmt_money(data.get('trainingCost', '')), '28mm')
    t_cost_txt = blank(g('trainingCostText'), '55mm')
    c_date, c_month, c_year = blank(g('contractDate'), '12mm'), blank(g('contractMonth'), '26mm'), blank(g('contractYear'), '14mm')
    co2 = g('companySignerName2')

    V = {'หลักสูตร': blank(g('courseName'), '120mm'), 'วันทำสัญญา': c_date, 'เดือนทำสัญญา': c_month, 'ปีทำสัญญา': c_year, 'บริษัท': company, 'ที่อยู่บริษัท': company_addr,
         'วันฝึก': t_date, 'เดือนฝึก': t_month, 'ปีฝึก': t_year, 'ค่าใช้จ่าย': t_cost, 'ค่าใช้จ่ายตัวอักษร': t_cost_txt}

    body = f"""
{P('course', '**หลักสูตร :** {หลักสูตร}', V, 'flush lead')}
{P('intro', 'สัญญาฉบับนี้ทำขึ้นเมื่อวันที่ {วันทำสัญญา} เดือน {เดือนทำสัญญา} พ.ศ. {ปีทำสัญญา} ระหว่าง {บริษัท} {ที่อยู่บริษัท} ซึ่งต่อไปนี้เรียกว่า **"บริษัทฯ"** ฝ่ายหนึ่งกับ', V)}{field_grid([
    # ชื่อในทะเบียนมีคำนำหน้าแล้ว → ป้าย "ชื่อ" (เดิม "นาย / นาง / นางสาว" ซ้ำกับคำนำหน้าในชื่อ) — ผู้ใช้สั่ง 2026-12-16
    emp_row_name(emp_name, g('employeeAge'), g('employeeIdCard')),
    emp_row_job(g('employeePosition'), g('employeeDepartment'), g('employeeCode')),
    emp_row_wide('ที่อยู่', g('employeeAddress')),
] + ([] if g('employeeAddress') else [emp_row_wide('', '')]))}
{P('employee', 'ซึ่งต่อไปในสัญญาจะเรียกว่า **"พนักงาน"** อีกฝ่ายหนึ่ง', V)}<div class="sec">{S('agree', 'ทั้งสองฝ่ายจึงได้ตกลงกันดังต่อไปนี้')}</div>
{P('c1', '**ข้อ 1.** บริษัทฯ จะส่งพนักงานไปศึกษา / ฝึกอบรม / สอบตามหลักสูตร ในวันที่ {วันฝึก} เดือน {เดือนฝึก} พ.ศ. {ปีฝึก} โดยบริษัทฯ จะรับผิดชอบค่าใช้จ่ายเกี่ยวกับการฝึกอบรมในครั้งนี้เป็นจำนวนเงิน {ค่าใช้จ่าย} บาท ({ค่าใช้จ่ายตัวอักษร}) ทั้งนี้ ค่าใช้จ่ายดังกล่าวไม่เกี่ยวข้องกับเงินเดือนที่พนักงานได้รับจากบริษัทฯ', V, 'cl')}
{P('c2', '**ข้อ 2.** พนักงานยินยอมที่จะเข้ารับการศึกษา / ฝึกอบรม / สอบตามหลักสูตร ดังที่ระบุไว้ในข้อ 1. โดยจะไม่ใช้เวลาทำงานของบริษัทฯ เพื่อกิจธุระแห่งการศึกษา / ฝึกอบรมนั้น ยกเว้นกรณีที่หัวข้อฝึกอบรมนั้นๆ ถูกจัดขึ้นแค่ตรงกับเวลาทำงานของพนักงานตามที่บริษัทฯ จัดไว้ ทั้งนี้พนักงานจะต้องได้รับการอนุมัติจากบริษัทฯ แล้วเท่านั้น', V, 'cl')}
{P('c3', '**ข้อ 3.** พนักงานยอมรับว่าเมื่อจบการศึกษาหรือการฝึกอบรมดังกล่าวแล้ว พนักงานจะอยู่ปฏิบัติงานให้แก่บริษัทฯ และจะนำความรู้ ความสามารถ และประสบการณ์ที่ได้จากการฝึกอบรมมาใช้เพื่อให้เกิดประโยชน์แก่บริษัทฯ พร้อมทั้งถ่ายทอดความรู้ ความสามารถ และประสบการณ์ที่ได้รับมาให้แก่พนักงานอื่นของบริษัทฯ นับแต่วันที่จบหลักสูตร', V, 'cl')}
{P('c4', '**ข้อ 4.** พนักงานยอมรับว่าหากบริษัทฯ ส่งพนักงานไปศึกษา / ฝึกอบรม / สอบตามหลักสูตร ตามที่ระบุไว้ในข้อ 1. แล้วพนักงานไม่สามารถเข้ารับการศึกษา / ฝึกอบรมได้จนจบหลักสูตร หรือไม่สามารถอยู่ปฏิบัติงานกับบริษัทฯ ตามระยะเวลาที่กำหนดได้ ไม่ว่าด้วยเหตุใดๆ อันเนื่องมาจากตัวพนักงานเอง พนักงานยินยอมชดใช้ค่าใช้จ่ายหรือค่าตอบแทนให้แก่บริษัทฯ ตามเงื่อนไขดังต่อไปนี้', V, 'cl')}
{P('c4.1', '**(1)**\u00a0\u00a0สำหรับหลักสูตรที่มีค่าใช้จ่ายไม่เกิน 60,000.00 (หกหมื่น) บาทต่อ 1 (หนึ่ง) หลักสูตร พนักงานจะต้องอยู่ปฏิบัติงานกับบริษัทฯ เป็นระยะเวลาอย่างน้อย 6 (หก) เดือน นับตั้งแต่วันที่จบหลักสูตร หากไม่สามารถอยู่ปฏิบัติงานกับบริษัทฯ ได้ครบกำหนด 6 (หก) เดือน พนักงานยินยอมชดเชยค่าใช้จ่ายคิดเป็น 100 (หนึ่งร้อย) % ของค่าใช้จ่ายที่เกิดขึ้น', V, 'sub')}
{P('c4.2', '**(2)**\u00a0\u00a0สำหรับหลักสูตรที่มีค่าใช้จ่ายตั้งแต่ 60,000.00 (หกหมื่น) บาทขึ้นไปต่อ 1 (หนึ่ง) หลักสูตร พนักงานจะต้องอยู่ปฏิบัติงานกับบริษัทฯ เป็นระยะเวลาอย่างน้อย 1 (หนึ่ง) ปี นับตั้งแต่วันที่จบหลักสูตร หากไม่สามารถอยู่ปฏิบัติงานกับบริษัทฯ ได้ครบ 1 (หนึ่ง) ปี พนักงานยินยอมชดเชยค่าใช้จ่ายคิดเป็น 100 (หนึ่งร้อย) % ของค่าใช้จ่ายที่เกิดขึ้น', V, 'sub')}
{P('c5', '**ข้อ 5.** ในช่วงระหว่างที่ยังศึกษา / ฝึกอบรม / สอบ ไม่จบหลักสูตร หากพนักงานกระทำความผิดใดๆ เป็นเหตุให้ได้รับโทษจำคุกหรือถูกเนรเทศ หรือได้รับโทษอื่นใดตามกฎหมาย ทำให้พนักงานไม่สามารถเข้ารับการศึกษา / ฝึกอบรมครบตามกำหนดระยะเวลาได้ พนักงานยินยอมชดใช้ค่าเสียหายให้แก่บริษัทฯ เท่ากับจำนวนที่ระบุไว้ในข้อ 4.', V, 'cl')}
{P('c6', '**ข้อ 6.** ในระหว่างที่พนักงานทำงานให้แก่บริษัทฯ ตามกำหนดระยะเวลาในข้อ 3. หากพนักงานกระทำการใดๆ อันฝ่าฝืนกฎระเบียบ ประกาศ คำสั่ง หรือข้อบังคับของบริษัทฯ อันเป็นผลให้พนักงานถูกลงโทษทางวินัยถึงขั้นให้ออก ปลดออก แล้วแต่กรณี ให้ถือว่าพนักงานไม่สามารถทำงานให้แก่บริษัทฯ ได้และยินยอมชดใช้ค่าเสียหายหรือค่าตอบแทนให้แก่บริษัทฯ ตามจำนวนที่ระบุไว้ในข้อ 4.', V, 'cl')}
{P('c7', '**ข้อ 7.** บริษัทฯ จะจ่ายเงินเดือนให้แก่พนักงานในช่วงระหว่างระยะเวลาที่พนักงานศึกษา / ฝึกอบรม / สอบ ตามที่ได้ตกลงกันและตามระเบียบของบริษัทฯ', V, 'cl')}
{P('c8', '**ข้อ 8.** ในกรณีที่บริษัทฯ ได้ส่งพนักงานไปศึกษา / ฝึกอบรม / สอบตามหลักสูตร หรือค่าใช้จ่ายใดๆ ที่เกิดขึ้นก็ตาม หากพนักงานไม่ดำเนินการไปศึกษา / ฝึกอบรม / สอบ ตามหลักสูตร ที่ตกลงไว้ ไม่ว่าด้วยเหตุใดๆ ก็ตาม พนักงานยินยอมชดใช้ค่าใช้จ่ายต่างๆ ทั้งหมดที่ได้ระบุไว้ในสัญญานี้ โดยพนักงานตกลงชำระให้แก่บริษัทฯ ภายใน 30 (สามสิบ) วัน นับตั้งแต่วันที่พนักงานไม่ได้ปฏิบัติตามที่ตกลงไว้', V, 'cl')}
{P('c9', '**ข้อ 9.** พนักงานยินยอมให้บริษัทฯ หักค่าชดใช้ใดๆ ที่พนักงานทำผิดสัญญาและจากจำนวนเงินใดๆ ที่พนักงานได้ผิดนัดชำระกับบริษัทฯ จากค่าจ้างที่พนักงานได้รับจากบริษัทฯ', V, 'cl')}
{P('waiver', 'อนึ่งการที่บริษัทฯ ไม่ใช้สิทธิหรือประวิงการใช้สิทธิ หรืออำนาจใดๆ ตามที่ระบุไว้ในสัญญานี้ในครั้งหนึ่งครั้งใด ไม่ถือว่าเป็นการที่บริษัทฯ สละสิทธิในเรื่องดังกล่าวต่อไป', V)}<div class="keep">
{P('witness', 'สัญญานี้ทำขึ้น 2 (สอง) ฉบับ คู่สัญญาทั้งสองฝ่ายได้อ่านและเข้าใจข้อความและเงื่อนไขต่างๆ แห่งสัญญาฉบับนี้โดยละเอียดตลอดครบถ้วนแล้ว เห็นว่าถูกต้องตามเจตนาทุกประการเพื่อเป็นหลักฐานจึงได้ลงลายมือชื่อ และประทับตรา (ถ้ามี) ไว้เป็นสำคัญและคู่สัญญาต่างยึดถือไว้ฝ่ายละหนึ่งฉบับ', V)}{hr_signatures([g('companySignerName'), co2], str(data.get('employeeSignerName', emp_name) or '').strip(),
               g('supervisorName'), (g('witness1Name'), g('witness2Name')), company_role='นายจ้าง/บริษัทฯ')}
</div>
"""
    return document('สัญญาเข้าศึกษา / ฝึกอบรม / สอบ', body, g('docNumber'), compact=True)


# เดิมฟังก์ชันซ้อนหัวกระดาษเขียนซ้ำอยู่ในไฟล์นี้และไฟล์หนังสือตักเตือน — ย้ายไป hr_doc_layout
_merge_multi_page = merge_multi_page


# ══════════════════════════════════════════════════════════════════════
# FLASK ROUTE
# ══════════════════════════════════════════════════════════════════════

def register_training_agreement_routes(app):
    """
    Register Flask route สำหรับ Training Agreement endpoint

    Endpoint: POST /generate_training_agreement
    Headers: X-API-Key (required ถ้าตั้งใน Render env)
    Body: JSON payload จาก GAS — ดู _build_training_html() สำหรับ keys ที่ใช้

    Returns:
        success: { success: True, pdfBase64, fileName }
        failure: { success: False, message } + HTTP 400/500
    """
    @app.route('/generate_training_agreement', methods=['POST'])
    def api_generate_training_agreement():
        try:
            from app import _check_key, _safe_error
            err = _check_key()
            if err: return err

            data = request.get_json()
            if not data:
                return jsonify({'success': False, 'message': 'No JSON body'}), 400

            html = _build_training_html(data)
            content_bytes = html_to_pdf(html)
            entity_key = data.get('entityKey', '')
            pdf_bytes = merge_multi_page(content_bytes, entity_key)
            pdf_b64 = base64.b64encode(pdf_bytes).decode('utf-8')

            # Sanitize filename — keep ASCII + Thai + safe chars only
            emp = (data.get('employeeName', '') or 'training')[:30]
            safe_name = ''.join(
                ch for ch in emp
                if ch.isalnum() or ch in '_- ' or '฀' <= ch <= '๿'
            ).strip() or 'training'

            return jsonify({
                'success': True,
                'pdfBase64': pdf_b64,
                'fileName': f'สัญญาฝึกอบรม_{safe_name}.pdf',
            })
        except Exception as e:
            logger.error(f'generate_training_agreement error: {e}')
            from app import _safe_error
            return jsonify(_safe_error(e, 'generate_training_agreement')), 500
