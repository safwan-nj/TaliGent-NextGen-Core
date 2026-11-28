import os
import json
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

def setup_word_styles(doc):
    style = doc.styles["Normal"]
    font = style.font
    font.name = 'Arial'
    font.size = Pt(12)

def create_detailed_report(filename, title, content_dict):
    doc = Document()
    
    # إعدادات الصفحة (اختياري)
    
    # العنوان الرئيسي للرسالة
    title_run = doc.add_heading(title, 0)
    title_run.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    for section_title, content in content_dict.items():
        h = doc.add_heading(section_title, level=1)
        
        if isinstance(content, list):
            for item in content:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p.add_run(str(item))
        elif isinstance(content, dict):
            for sub_title, description in content.items():
                sub_h = doc.add_heading(sub_title, level=2)
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p.add_run(str(description))
        else:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.add_run(str(content))

    doc.save(filename)
    print(f"تم إنشاء التقرير بنجاح في: {filename}")

if __name__ == "__main__":
    # تحديد المسار المطلق لملف البيانات بناءً على موقع السكربت
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_path = os.path.join(script_dir, '..', 'data', 'report_data.json')
    
    if os.path.exists(data_path):
        with open(data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        create_detailed_report("Detailed_Report_Draft.docx", "تقرير رسالة الماجستير: نظام TaliGent-NextGen", data)
    else:
        print(f"خطأ: لم يتم العثور على ملف البيانات في {data_path}")