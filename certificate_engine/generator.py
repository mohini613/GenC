import os
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from certificate_engine.qr_utils import generate_qr_code
from certificate_engine.templates import TEMPLATES

def generate_pdf_certificate(data, template_id, output_path):
    """
    Generates a single PDF certificate using ReportLab.
    """
    template = TEMPLATES.get(str(template_id), TEMPLATES["1"])
    
    c = canvas.Canvas(output_path, pagesize=landscape(letter))
    width, height = landscape(letter)
    
    # Background
    c.setFillColorRGB(*template["bg_color"])
    c.rect(0, 0, width, height, fill=1, stroke=0)
    
    # Inner border
    c.setStrokeColorRGB(*template["accent_color"])
    c.setLineWidth(5)
    c.rect(30, 30, width-60, height-60)
    
    c.setStrokeColorRGB(1, 1, 1)
    c.setLineWidth(2)
    c.rect(40, 40, width-80, height-80)

    # Logo placeholder text (Top-Left)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 24)
    c.drawString(60, height - 80, "GenC")
    
    # Title
    c.setFillColorRGB(*template["accent_color"])
    c.setFont("Helvetica-Bold", 36)
    c.drawCentredString(width/2.0, height - 120, template["title"])
    
    # Subtitle
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica", 18)
    c.drawCentredString(width/2.0, height - 160, "This is to certify that")
    
    # Recipient Name
    c.setFont("Helvetica-Bold", 48)
    c.drawCentredString(width/2.0, height - 240, data.get("name", "Recipient Name"))
    
    # Course / Event Name
    c.setFont("Helvetica", 18)
    c.drawCentredString(width/2.0, height - 300, f"has successfully completed the {data.get('course', 'Course/Event')}")
    
    # Date & Issued By
    c.setFont("Helvetica", 14)
    c.drawString(100, 100, f"Date: {data.get('date', 'YYYY-MM-DD')}")
    c.drawString(width - 250, 100, f"Issued by: {data.get('issuer', 'Organization')}")
    
    # Signatures lines
    c.setStrokeColorRGB(1, 1, 1)
    c.setLineWidth(1)
    c.line(100, 120, 250, 120)
    c.line(width - 250, 120, width - 100, 120)
    
    # Add QR code
    qr_path = f"/tmp/qr_{data.get('name', 'test').replace(' ', '_')}.png"
    generate_qr_code(data.get("name", ""), data.get("date", ""), qr_path)
    # Paste QR in bottom middle
    c.drawImage(qr_path, (width/2.0) - 40, 60, width=80, height=80)
    
    c.save()
    return output_path

def generate_docx_certificate(data, template_id, output_path):
    """
    Generates a single DOCX certificate using python-docx.
    """
    template = TEMPLATES.get(str(template_id), TEMPLATES["1"])
    doc = Document()
    
    # Set page size to landscape letter
    section = doc.sections[0]
    new_width, new_height = section.page_height, section.page_width
    section.orientation = 1
    section.page_width = new_width
    section.page_height = new_height
    
    doc.add_heading("GenC Platform", 0)
    
    title = doc.add_paragraph(template["title"])
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title.runs[0]
    title_run.font.size = Pt(36)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor(int(template["accent_color"][0]*255), int(template["accent_color"][1]*255), int(template["accent_color"][2]*255))
    
    subtitle = doc.add_paragraph("This is to certify that")
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    name = doc.add_paragraph(data.get("name", "Recipient Name"))
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name_run = name.runs[0]
    name_run.font.size = Pt(48)
    name_run.font.bold = True
    
    course = doc.add_paragraph(f"has successfully completed the {data.get('course', 'Course/Event')}")
    course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    details = doc.add_paragraph()
    details.add_run(f"Date: {data.get('date', 'YYYY-MM-DD')}\t\t\t\t\t\t")
    details.add_run(f"Issued by: {data.get('issuer', 'Organization')}")
    
    # Add QR code
    qr_path = f"/tmp/qr_{data.get('name', 'test').replace(' ', '_')}.png"
    generate_qr_code(data.get("name", ""), data.get("date", ""), qr_path)
    doc.add_picture(qr_path, width=Inches(1.0))
    last_paragraph = doc.paragraphs[-1]
    last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.save(output_path)
    return output_path
