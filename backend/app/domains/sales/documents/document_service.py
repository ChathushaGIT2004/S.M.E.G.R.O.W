from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
from io import BytesIO
from html import escape

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.smtp_service import smtp_delivery_service
from app.core.media_storage import media_path_from_url
from app.models.business import Business
from app.domains.business.businesses.branding import business_snapshot, merged_invoice_settings
from app.domains.sales.documents.repository import repository
from app.domains.sales.documents.public_link import public_document_link_service


class SalesDocumentDeliveryService:
    def _get(self, db: Session, *, business_id: int, document_id: int):
        document = repository.get_document_for_business(
            db, document_id=document_id, business_id=business_id
        )
        if not document:
            raise HTTPException(status_code=404, detail="Sales document not found.")
        return document, repository.list_lines(db, document_id=document_id)

    def _context(self, db: Session, business_id: int, document):
        business = db.get(Business, business_id)
        current = business_snapshot(business) if business else {"name": "SMEGROW Business"}
        identity = dict(document.business_snapshot or current)
        invoice_settings = merged_invoice_settings(document.invoice_settings_snapshot or (business.invoice_settings if business else None))
        return business, identity, invoice_settings

    def pdf(self, db: Session, *, business_id: int, document_id: int):
        try:
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_RIGHT
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        except ImportError as exc:
            raise HTTPException(status_code=500, detail="reportlab is required for PDF document generation") from exc

        document, lines = self._get(db, business_id=business_id, document_id=document_id)
        _, identity, invoice_settings = self._context(db, business_id, document)
        branding = identity.get("branding") or {}
        accent = branding.get("accent_color") or "#2468AA"
        try:
            accent_color = colors.HexColor(accent)
        except Exception:
            accent_color = colors.HexColor("#2468AA")

        stream = BytesIO()
        doc = SimpleDocTemplate(
            stream, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
            topMargin=14 * mm, bottomMargin=14 * mm,
        )
        styles = getSampleStyleSheet()
        normal = styles["Normal"]
        small = ParagraphStyle("Small", parent=normal, fontSize=8.5, leading=11, textColor=colors.HexColor("#4B5563"))
        label = ParagraphStyle("Label", parent=small, fontSize=7.5, textColor=colors.HexColor("#6B7280"), spaceAfter=2)
        right = ParagraphStyle("Right", parent=normal, alignment=TA_RIGHT)
        title_style = ParagraphStyle("DocTitle", parent=styles["Title"], fontSize=24, textColor=accent_color, alignment=TA_RIGHT, leading=28)
        company_style = ParagraphStyle("Company", parent=styles["Heading2"], fontSize=16, leading=19, textColor=colors.HexColor("#111827"))

        business_name = identity.get("legal_name") or identity.get("name") or "SMEGROW Business"
        logo = None
        logo_path = media_path_from_url(identity.get("logo_url")) if invoice_settings.get("show_logo", True) else None
        if logo_path:
            try:
                logo = Image(str(logo_path), width=22 * mm, height=22 * mm, kind="proportional")
            except Exception:
                logo = None

        company_lines = [Paragraph(str(business_name), company_style)]
        for value in [identity.get("address"), identity.get("contact_number"), identity.get("email"), identity.get("website")]:
            if value:
                company_lines.append(Paragraph(str(value), small))
        if invoice_settings.get("show_registration_number", True) and identity.get("registration_no"):
            company_lines.append(Paragraph(f"Reg No: {identity['registration_no']}", small))
        if invoice_settings.get("show_tax_id", True) and identity.get("tax_id"):
            company_lines.append(Paragraph(f"Tax/TIN: {identity['tax_id']}", small))

        doc_type = document.document_type.title()
        header_left = [[logo or Spacer(22 * mm, 22 * mm), company_lines]] if logo else [[company_lines]]
        left_table = Table(header_left, colWidths=[28 * mm, 82 * mm] if logo else [110 * mm])
        left_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0,0),(-1,-1),0), ("RIGHTPADDING",(0,0),(-1,-1),5)]))
        meta = [
            Paragraph(doc_type.upper(), title_style),
            Paragraph(f"<b>{document.document_number or document.document_id}</b>", right),
            Paragraph(f"Date: {document.document_date}", small),
        ]
        if document.document_type == "INVOICE" and document.due_date:
            meta.append(Paragraph(f"Due: {document.due_date}", small))
        if document.document_type == "QUOTATION" and document.expiry_date:
            meta.append(Paragraph(f"Valid until: {document.expiry_date}", small))
        header = Table([[left_table, meta]], colWidths=[118 * mm, 58 * mm])
        header.setStyle(TableStyle([("VALIGN", (0,0),(-1,-1),"TOP"), ("LINEBELOW",(0,0),(-1,0),1.2,accent_color), ("BOTTOMPADDING",(0,0),(-1,-1),10)]))

        story = [header, Spacer(1, 8 * mm)]
        customer = document.customer_snapshot or {}
        customer_name = customer.get("name") or "Walk-in / Unspecified"
        bill = [Paragraph("BILL TO", label), Paragraph(f"<b>{customer_name}</b>", normal)]
        for key in ["address", "contact_number", "email"]:
            if customer.get(key):
                bill.append(Paragraph(str(customer[key]), small))
        details = [Paragraph("DOCUMENT DETAILS", label)]
        if document.sale_channel:
            details.append(Paragraph(f"Channel: {document.sale_channel}", small))
        if document.payment_terms:
            details.append(Paragraph(f"Terms: {document.payment_terms}", small))
        info = Table([[bill, details]], colWidths=[105 * mm, 71 * mm])
        info.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"), ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#E5E7EB")), ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#F9FAFB")), ("PADDING",(0,0),(-1,-1),8)]))
        story += [info, Spacer(1, 6 * mm)]

        show_images = bool(invoice_settings.get("show_product_images", True))
        headers = (["", "Item", "Qty", "Unit Price", "Discount", "Tax", "Total"] if show_images else ["Item", "Qty", "Unit Price", "Discount", "Tax", "Total"])
        data = [headers]
        for line in lines:
            name = line.item_name or line.description or f"Item {line.line_id}"
            name_cell = [Paragraph(f"<b>{name}</b>", small)]
            if line.item_code:
                name_cell.append(Paragraph(str(line.item_code), label))
            row = [name_cell, str(line.quantity), f"{line.unit_price:,.2f}", f"{line.discount_amount:,.2f}", f"{line.tax_amount:,.2f}", f"{line.total_amount:,.2f}"]
            if show_images:
                thumb = ""
                image = line.image_snapshot or {}
                image_path = media_path_from_url(image.get("url"))
                if image_path:
                    try:
                        thumb = Image(str(image_path), width=11 * mm, height=11 * mm, kind="proportional")
                    except Exception:
                        thumb = ""
                row.insert(0, thumb)
            data.append(row)

        widths = ([14*mm, 67*mm, 14*mm, 25*mm, 21*mm, 18*mm, 27*mm] if show_images else [78*mm, 16*mm, 28*mm, 22*mm, 19*mm, 29*mm])
        lines_table = Table(data, repeatRows=1, colWidths=widths)
        lines_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), accent_color),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#E5E7EB")),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("ALIGN", (-5,1), (-1,-1), "RIGHT"),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F9FAFB")]),
            ("TOPPADDING", (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ]))
        story += [lines_table, Spacer(1, 6 * mm)]

        totals = [
            ["Subtotal", document.net_amount],
            ["Discount", -document.discount_amount],
            ["Tax", document.tax_amount],
            ["TOTAL", document.gross_amount],
            ["Paid", document.paid_amount],
            ["Balance", document.remaining_amount],
        ]
        totals_table = Table([[Paragraph(str(k), small), f"{v:,.2f}"] for k, v in totals], colWidths=[42 * mm, 36 * mm], hAlign="RIGHT")
        totals_table.setStyle(TableStyle([
            ("ALIGN", (1,0), (1,-1), "RIGHT"),
            ("LINEABOVE", (0,3), (-1,3), 1, accent_color),
            ("FONTNAME", (0,3), (-1,3), "Helvetica-Bold"),
            ("TEXTCOLOR", (0,3), (-1,3), accent_color),
            ("TOPPADDING", (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ]))
        story.append(totals_table)

        bank = identity.get("bank_details") or {}
        if invoice_settings.get("show_bank_details", True) and any(bank.values()):
            bank_lines = [Paragraph("PAYMENT DETAILS", label)]
            for lab, key in [("Bank", "bank_name"), ("Branch", "branch"), ("Account Name", "account_name"), ("Account No.", "account_number")]:
                if bank.get(key):
                    bank_lines.append(Paragraph(f"{lab}: {bank[key]}", small))
            story += [Spacer(1, 5 * mm), *bank_lines]
        if document.notes:
            story += [Spacer(1, 4 * mm), Paragraph(f"<b>Notes:</b> {document.notes}", small)]
        footer = invoice_settings.get("invoice_footer") or invoice_settings.get("default_notes")
        if footer:
            story += [Spacer(1, 7 * mm), Paragraph(str(footer), small)]

        doc.build(story)
        stream.seek(0)
        return document, stream

    def digital_link(self, db: Session, *, business_id: int, document_id: int) -> dict[str, object]:
        document, _ = self._get(db, business_id=business_id, document_id=document_id)
        if document.document_type != "INVOICE":
            raise HTTPException(status_code=400, detail="Digital review links are available for invoices only.")
        if document.document_status in {"DRAFT", "CANCELLED"}:
            raise HTTPException(status_code=400, detail="Issue the invoice before sharing its digital link.")
        url = public_document_link_service.frontend_url(
            document_id=document.document_id,
            business_id=business_id,
        )
        return {
            "document_id": document.document_id,
            "document_number": document.document_number,
            "digital_url": url,
            "expires_in_days": int(getattr(settings, "PUBLIC_INVOICE_LINK_DAYS", 120)),
        }

    def email(self, db: Session, *, business_id: int, document_id: int, to_email: str | None = None):
        document, pdf = self.pdf(db, business_id=business_id, document_id=document_id)
        _, identity, invoice_settings = self._context(db, business_id, document)
        customer = document.customer_snapshot or {}
        recipient = to_email or customer.get("email")
        if not recipient:
            raise HTTPException(status_code=400, detail="Customer email is not available.")

        business_name = identity.get("name") or "SMEGROW Business"
        message = EmailMessage()
        message["Subject"] = f"{document.document_type.title()} {document.document_number or document.document_id} - {business_name}"
        message["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
        message["To"] = recipient

        digital_url = None
        if document.document_type == "INVOICE" and document.document_status not in {"DRAFT", "CANCELLED"}:
            digital_url = public_document_link_service.frontend_url(
                document_id=document.document_id,
                business_id=business_id,
            )

        body = (
            f"Dear {customer.get('name') or 'Customer'},\n\n"
            f"Please find attached {document.document_type.lower()} "
            f"{document.document_number or document.document_id} from {business_name}.\n"
        )
        if document.document_type == "INVOICE" and document.due_date:
            body += f"Due date: {document.due_date}.\n"
        if digital_url:
            body += (
                "\nView your digital invoice online:\n"
                f"{digital_url}\n\n"
                "You can also leave a review for this purchase from the digital invoice page.\n"
                f"Leave a review: {digital_url}#review\n"
            )
        body += f"\n{invoice_settings.get('default_notes') or 'Thank you for your business.'}\n"
        message.set_content(body)

        if digital_url:
            customer_name = escape(str(customer.get("name") or "Customer"))
            safe_business = escape(str(business_name))
            safe_number = escape(str(document.document_number or document.document_id))
            safe_url = escape(digital_url, quote=True)
            safe_note = escape(str(invoice_settings.get("default_notes") or "Thank you for your business."))
            due_html = f"<p><b>Due date:</b> {escape(str(document.due_date))}</p>" if document.due_date else ""
            html_body = (
                '<!doctype html><html><body style="font-family:Arial,sans-serif;color:#172033;line-height:1.6">'
                '<div style="max-width:620px;margin:auto;padding:28px">'
                f'<p>Dear {customer_name},</p>'
                f'<p>Your invoice <b>{safe_number}</b> from <b>{safe_business}</b> is attached.</p>'
                f'{due_html}'
                f'<p style="margin:26px 0 12px"><a href="{safe_url}" style="display:inline-block;padding:12px 18px;border-radius:10px;background:#2468aa;color:white;text-decoration:none;font-weight:700">View Digital Invoice</a></p>'
                f'<p style="margin:0 0 24px"><a href="{safe_url}#review" style="color:#2468aa;font-weight:700">Leave a Review</a></p>'
                '<p>You can view the invoice online and leave a review for this purchase from the same secure page.</p>'
                f'<p>{safe_note}</p>'
                '</div></body></html>'
            )
            message.add_alternative(html_body, subtype="html")

        message.add_attachment(
            pdf.read(), maintype="application", subtype="pdf",
            filename=f"{document.document_type.lower()}-{document.document_number or document.document_id}.pdf",
        )
        try:
            smtp_delivery_service.send_message(message)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Unable to send document email: {exc}") from exc

        history = list(document.email_history or [])
        history.append({
            "recipient": recipient,
            "sent_at": datetime.now(timezone.utc).isoformat(),
            "document_number": document.document_number,
            "digital_invoice_included": bool(digital_url),
        })
        document.email_history = history[-50:]
        db.commit()
        db.refresh(document)
        return {
            "recipient": recipient,
            "document_id": document.document_id,
            "sent": True,
            "sent_at": history[-1]["sent_at"],
            "digital_url": digital_url,
        }


document_delivery_service = SalesDocumentDeliveryService()
