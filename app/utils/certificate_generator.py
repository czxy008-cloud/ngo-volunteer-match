import os
import qrcode
import secrets
from datetime import date
from typing import Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from io import BytesIO
from PIL import Image
from app.core.config import settings


def generate_certificate_no() -> str:
    today = date.today().strftime("%Y%m%d")
    random_part = secrets.token_hex(4).upper()
    return f"NGO-{today}-{random_part}"


def generate_verify_token() -> str:
    return secrets.token_urlsafe(32)


def generate_qr_code(verify_token: str, certificate_no: str, base_url: str = "") -> str:
    verify_path = f"/api/certificates/verify/public?token={verify_token}"
    verify_url = base_url.rstrip("/") + verify_path if base_url else verify_path
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(verify_url)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color="black", back_color="white")

    os.makedirs(settings.CERTIFICATE_DIR, exist_ok=True)
    qr_filename = f"qr_{certificate_no}.png"
    qr_path = os.path.join(settings.CERTIFICATE_DIR, qr_filename)
    qr_img.save(qr_path)

    return qr_path.replace("\\", "/")


def register_chinese_font():
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/msyh.ttf",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                pdfmetrics.registerFont(TTFont("Chinese", fp))
                return True
            except Exception:
                continue
    return False


def generate_certificate_pdf(
    certificate_no: str,
    volunteer_name: str,
    project_title: str,
    total_hours: float,
    issued_date: date,
    qr_code_path: str,
) -> str:
    os.makedirs(settings.CERTIFICATE_DIR, exist_ok=True)
    pdf_path = os.path.join(settings.CERTIFICATE_DIR, f"{certificate_no}.pdf")

    c = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4

    font_registered = register_chinese_font()
    font_name = "Chinese" if font_registered else "Helvetica"

    c.setFillColor(colors.HexColor("#1a5276"))
    c.rect(0, height - 40 * mm, width, 40 * mm, fill=1, stroke=0)

    c.setFillColor(colors.white)
    if font_registered:
        c.setFont(font_name, 28)
    else:
        c.setFont(font_name, 24)
    c.drawCentredString(width / 2, height - 25 * mm, "Volunteer Service Certificate")

    if font_registered:
        c.setFont(font_name, 14)
    c.drawCentredString(width / 2, height - 32 * mm, "志愿服务证书")

    c.setFillColor(colors.HexColor("#2c3e50"))
    if font_registered:
        c.setFont(font_name, 16)
    c.drawString(30 * mm, height - 60 * mm, f"Certificate No.: {certificate_no}")

    if font_registered:
        c.setFont(font_name, 14)
    c.drawString(30 * mm, height - 75 * mm, f"This is to certify that")

    c.setFillColor(colors.HexColor("#e74c3c"))
    if font_registered:
        c.setFont(font_name, 22)
    else:
        c.setFont(font_name, 18)
    c.drawCentredString(width / 2, height - 88 * mm, volunteer_name)

    c.setFillColor(colors.HexColor("#2c3e50"))
    if font_registered:
        c.setFont(font_name, 14)
    c.drawString(30 * mm, height - 105 * mm, f"has completed volunteer service for:")

    if font_registered:
        c.setFont(font_name, 16)
    c.drawString(30 * mm, height - 115 * mm, f"Project: {project_title}")

    c.drawString(30 * mm, height - 130 * mm, f"Total service hours: {total_hours:.2f} hours")
    c.drawString(30 * mm, height - 145 * mm, f"Issue date: {issued_date.strftime('%Y-%m-%d')}")

    if os.path.exists(qr_code_path):
        qr_img = Image.open(qr_code_path)
        qr_width = 40 * mm
        qr_height = 40 * mm
        c.drawImage(
            qr_code_path,
            width - 60 * mm,
            height - 155 * mm,
            width=qr_width,
            height=qr_height,
        )
        if font_registered:
            c.setFont(font_name, 10)
        c.drawCentredString(width - 40 * mm, height - 162 * mm, "Scan to verify")

    c.setStrokeColor(colors.HexColor("#1a5276"))
    c.setLineWidth(2)
    c.rect(15 * mm, 15 * mm, width - 30 * mm, height - 30 * mm, fill=0, stroke=1)

    c.showPage()
    c.save()

    return pdf_path.replace("\\", "/")
