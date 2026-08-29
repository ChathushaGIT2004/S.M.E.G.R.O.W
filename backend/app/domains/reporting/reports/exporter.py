from __future__ import annotations

import csv
from io import BytesIO, StringIO
from pathlib import Path

from fastapi import HTTPException

from app.core.media_storage import media_path_from_url


class ReportExporter:
    @staticmethod
    def _fmt(value, fmt="text"):
        if value is None:
            return ""
        if fmt == "money":
            try: return f"{float(value):,.2f}"
            except Exception: return str(value)
        if fmt == "percent":
            try: return f"{float(value):,.2f}%"
            except Exception: return str(value)
        if fmt == "number":
            try: return f"{float(value):,.2f}" if float(value) % 1 else f"{int(float(value)):,}"
            except Exception: return str(value)
        return str(value)

    def csv(self, report: dict):
        out = StringIO(newline="")
        writer = csv.writer(out)
        writer.writerow([report["title"]])
        writer.writerow([report["business"]["business_name"]])
        writer.writerow([report["period"]["label"]])
        writer.writerow([])
        group_summary = report.get("group_summary") or {}
        if group_summary.get("rows"):
            writer.writerow(["Grouped Summary"])
            writer.writerow([c["label"] for c in group_summary["columns"]])
            for row in group_summary["rows"]:
                writer.writerow([self._fmt(row.get(c["key"]), c.get("format")) for c in group_summary["columns"]])
            writer.writerow([])
        writer.writerow([c["label"] for c in report["columns"]])
        for row in report["rows"]:
            if row.get("is_section"):
                writer.writerow([row.get("section") or row.get("account_name") or row.get("description") or ""])
                continue
            writer.writerow([self._fmt(row.get(c["key"]), c.get("format")) for c in report["columns"]])
        data = out.getvalue().encode("utf-8-sig")
        return BytesIO(data)

    def xlsx(self, report: dict):
        try:
            from openpyxl import Workbook
            from openpyxl.chart import BarChart, LineChart, PieChart, Reference
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        except ImportError as exc:
            raise HTTPException(500, "openpyxl is required for Excel report export") from exc

        wb = Workbook()
        ws = wb.active
        ws.title = "Report"
        branding = report["business"].get("branding") or {}
        accent = str(branding.get("accent_color") or branding.get("primary_color") or "2468AA").replace("#", "")[:6]
        dark = "172033"; muted = "657386"; light = "EAF0F7"
        thin = Side(style="thin", color="D5DEE9")

        max_col = max(2, len(report["columns"]))
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
        ws["A1"] = report["business"]["business_name"]
        ws["A1"].font = Font(size=16, bold=True, color=dark)
        ws["A1"].alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 28

        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
        ws["A2"] = report["title"]
        ws["A2"].font = Font(size=20, bold=True, color=accent)
        ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=max_col)
        ws["A3"] = report["period"]["label"]
        ws["A3"].font = Font(size=10, color=muted)

        row_no = 5
        if report["summary"]:
            ws.cell(row_no, 1, "Executive Summary")
            ws.cell(row_no, 1).font = Font(bold=True, color=dark)
            row_no += 1
            for metric in report["summary"]:
                ws.cell(row_no, 1, metric["label"])
                ws.cell(row_no, 2, metric["value"])
                ws.cell(row_no, 1).font = Font(color=muted)
                ws.cell(row_no, 2).font = Font(bold=True)
                if metric.get("format") == "money": ws.cell(row_no, 2).number_format = '#,##0.00'
                elif metric.get("format") == "percent": ws.cell(row_no, 2).number_format = '0.00%'
                row_no += 1
            row_no += 1

        if report["warnings"]:
            ws.cell(row_no, 1, "Important Notes")
            ws.cell(row_no, 1).font = Font(bold=True, color="9A5A00")
            row_no += 1
            for warning in report["warnings"]:
                ws.merge_cells(start_row=row_no, start_column=1, end_row=row_no, end_column=max_col)
                ws.cell(row_no, 1, warning)
                ws.cell(row_no, 1).fill = PatternFill("solid", fgColor="FFF4D6")
                row_no += 1
            row_no += 1

        group_summary = report.get("group_summary") or {}
        if group_summary.get("rows"):
            ws.cell(row_no, 1, "Grouped Summary").font = Font(bold=True, color=dark)
            row_no += 1
            for idx, col in enumerate(group_summary["columns"], 1):
                cell = ws.cell(row_no, idx, col["label"]); cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor=accent)
            row_no += 1
            for row in group_summary["rows"]:
                for idx, col in enumerate(group_summary["columns"], 1):
                    cell = ws.cell(row_no, idx, row.get(col["key"])); cell.border = Border(bottom=thin)
                    if col.get("format") == "money": cell.number_format = '#,##0.00'
                row_no += 1
            row_no += 1

        header_row = row_no
        for idx, col in enumerate(report["columns"], 1):
            cell = ws.cell(header_row, idx, col["label"])
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=accent)
            cell.alignment = Alignment(vertical="center")
        row_no += 1

        for row in report["rows"]:
            if row.get("is_section"):
                label = row.get("section") or row.get("account_name") or row.get("description") or "Section"
                ws.merge_cells(start_row=row_no, start_column=1, end_row=row_no, end_column=max_col)
                cell = ws.cell(row_no, 1, label)
                cell.font = Font(bold=True, color=dark)
                cell.fill = PatternFill("solid", fgColor=light)
                row_no += 1
                continue
            for idx, col in enumerate(report["columns"], 1):
                value = row.get(col["key"])
                cell = ws.cell(row_no, idx, value)
                cell.border = Border(bottom=thin)
                fmt = col.get("format")
                if fmt == "money": cell.number_format = '#,##0.00'
                elif fmt == "percent": cell.number_format = '0.00'
                elif fmt == "date": cell.number_format = 'yyyy-mm-dd'
            if row.get("is_total"):
                for cell in ws[row_no]: cell.font = Font(bold=True)
            row_no += 1

        ws.freeze_panes = f"A{header_row + 1}"
        if report["rows"] and report["columns"]:
            ws.auto_filter.ref = f"A{header_row}:{ws.cell(row_no-1, max_col).coordinate}"
        from openpyxl.utils import get_column_letter
        for col_idx in range(1, max_col + 1):
            letter = get_column_letter(col_idx)
            values = [str(ws.cell(r, col_idx).value or "") for r in range(1, min(ws.max_row, 250) + 1)]
            ws.column_dimensions[letter].width = min(38, max(12, max((len(v) for v in values), default=10) + 2))

        # Optional chart sheet uses already-aggregated preview chart data.
        if report.get("charts"):
            cs = wb.create_sheet("Charts")
            chart_row = 1
            for n, chart in enumerate(report["charts"], 1):
                cs.cell(chart_row, 1, chart["title"]).font = Font(bold=True, size=13)
                cs.cell(chart_row + 1, 1, "Category"); cs.cell(chart_row + 1, 2, "Value")
                for i, (label, value) in enumerate(zip(chart["labels"], chart["values"]), chart_row + 2):
                    cs.cell(i, 1, label); cs.cell(i, 2, value)
                end = chart_row + 1 + len(chart["labels"])
                typ = chart.get("type", "BAR")
                if typ == "LINE": obj = LineChart()
                elif typ == "PIE": obj = PieChart()
                else: obj = BarChart()
                obj.title = chart["title"]
                obj.height = 8; obj.width = 14
                data = Reference(cs, min_col=2, min_row=chart_row + 1, max_row=end)
                cats = Reference(cs, min_col=1, min_row=chart_row + 2, max_row=end)
                obj.add_data(data, titles_from_data=True); obj.set_categories(cats)
                cs.add_chart(obj, f"D{chart_row}")
                chart_row = max(end + 3, chart_row + 18)

        cfg = wb.create_sheet("Report Configuration")
        cfg.append(["Report", report["title"]]); cfg.append(["Business", report["business"]["business_name"]]); cfg.append(["Period", report["period"]["label"]]); cfg.append(["Generated By", report["business"].get("generated_by") or ""]); cfg.append(["Generated At", str(report["generated_at"])])
        cfg.column_dimensions["A"].width = 24; cfg.column_dimensions["B"].width = 60
        for cell in cfg[1]: cell.font = Font(bold=True)

        stream = BytesIO(); wb.save(stream); stream.seek(0); return stream

    def pdf(self, report: dict):
        try:
            from reportlab.graphics.charts.barcharts import VerticalBarChart
            from reportlab.graphics.charts.linecharts import HorizontalLineChart
            from reportlab.graphics.charts.piecharts import Pie
            from reportlab.graphics.shapes import Drawing, String
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_LEFT, TA_RIGHT
            from reportlab.lib.pagesizes import A4, landscape, portrait
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        except ImportError as exc:
            raise HTTPException(500, "reportlab is required for PDF report export") from exc

        appearance = report.get("appearance") or {}
        page_size = landscape(A4) if str(appearance.get("orientation", "LANDSCAPE")).upper() == "LANDSCAPE" else portrait(A4)
        stream = BytesIO()
        doc = SimpleDocTemplate(stream, pagesize=page_size, rightMargin=15*mm, leftMargin=15*mm, topMargin=14*mm, bottomMargin=17*mm)
        styles = getSampleStyleSheet()
        branding = report["business"].get("branding") or {}
        accent_hex = str(branding.get("accent_color") or branding.get("primary_color") or "#2468AA")
        try: accent = colors.HexColor(accent_hex)
        except Exception: accent = colors.HexColor("#2468AA")
        dark = colors.HexColor("#162235"); muted = colors.HexColor("#657386"); line = colors.HexColor("#DCE4ED"); soft = colors.HexColor("#F3F6FA")
        title_style = ParagraphStyle("ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=dark, alignment=TA_LEFT, spaceAfter=3)
        sub_style = ParagraphStyle("ReportSub", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=muted)
        section_style = ParagraphStyle("Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=dark, spaceBefore=8, spaceAfter=6)
        note_style = ParagraphStyle("Note", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=dark)
        story=[]

        # Branded header.
        header_left=[]
        logo_path = media_path_from_url(report["business"].get("logo_url")) if appearance.get("show_logo", True) else None
        if logo_path:
            try: header_left.append(Image(str(logo_path), width=17*mm, height=17*mm))
            except Exception: pass
        biz_name = report["business"].get("legal_name") or report["business"]["business_name"]
        details = [biz_name]
        if appearance.get("show_business_details", True):
            for value in [report["business"].get("address"), report["business"].get("contact_number"), report["business"].get("email")]:
                if value: details.append(str(value))
            if report["business"].get("registration_no"): details.append(f"Reg: {report['business']['registration_no']}")
            if report["business"].get("tax_id"): details.append(f"Tax/TIN: {report['business']['tax_id']}")
        biz_par = Paragraph("<b>%s</b><br/>%s" % (details[0], "<br/>".join(details[1:])), note_style)
        header = Table([[header_left[0] if header_left else "", biz_par]], colWidths=[20*mm if header_left else 1*mm, None])
        header.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),5)]))
        story += [header, Spacer(1, 4*mm), Paragraph(report["title"], title_style), Paragraph(report["period"]["label"], sub_style), Spacer(1, 4*mm)]

        if appearance.get("show_summary", True) and report.get("summary"):
            story.append(Paragraph("Executive Summary", section_style))
            cells=[]
            for m in report["summary"][:8]:
                val=self._fmt(m.get("value"),m.get("format")); cells.append([Paragraph(m["label"],sub_style),Paragraph(f"<b>{val}</b>",note_style)])
            summary_table=Table(cells, colWidths=[38*mm,32*mm], hAlign="LEFT")
            summary_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),soft),("BOX",(0,0),(-1,-1),0.5,line),("INNERGRID",(0,0),(-1,-1),0.25,line),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
            story += [summary_table, Spacer(1,3*mm)]

        for warning in report.get("warnings") or []:
            w=Table([[Paragraph(f"<b>Important:</b> {warning}",note_style)]],colWidths=[doc.width])
            w.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#FFF4D6")),("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#E3B45A")),("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)])); story += [w,Spacer(1,2*mm)]

        group_summary = report.get("group_summary") or {}
        if group_summary.get("rows"):
            story.append(Paragraph("Grouped Summary", section_style))
            gh=[Paragraph(f"<b>{c['label']}</b>",note_style) for c in group_summary["columns"]]
            gd=[gh]+[[Paragraph(self._fmt(row.get(c["key"]),c.get("format")),note_style) for c in group_summary["columns"]] for row in group_summary["rows"]]
            gt=Table(gd,repeatRows=1,hAlign="LEFT")
            gt.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),accent),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),0.25,line),("VALIGN",(0,0),(-1,-1),"TOP"),("FONTSIZE",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))
            story += [gt,Spacer(1,3*mm)]

        if appearance.get("show_charts", True):
            for chart in report.get("charts") or []:
                if not chart.get("labels"): continue
                d=Drawing(min(doc.width,170*mm),58*mm)
                labels=chart["labels"][:12]; vals=[float(x or 0) for x in chart["values"][:12]]
                if chart.get("type")=="PIE":
                    obj=Pie();obj.x=25;obj.y=5;obj.width=120;obj.height=120;obj.data=vals;obj.labels=labels
                elif chart.get("type")=="LINE":
                    obj=HorizontalLineChart();obj.x=35;obj.y=20;obj.height=100;obj.width=400;obj.data=[vals];obj.categoryAxis.categoryNames=labels
                else:
                    obj=VerticalBarChart();obj.x=35;obj.y=20;obj.height=100;obj.width=400;obj.data=[vals];obj.categoryAxis.categoryNames=labels;obj.categoryAxis.labels.angle=25;obj.categoryAxis.labels.fontSize=6
                d.add(obj); d.add(String(5,150,chart.get("title") or "Chart",fontName="Helvetica-Bold",fontSize=9,fillColor=dark)); story += [KeepTogether([d]),Spacer(1,2*mm)]

        if appearance.get("show_detail_table", True) and report.get("columns"):
            story.append(Paragraph("Detailed Report", section_style))
            headers=[Paragraph(f"<b>{c['label']}</b>",note_style) for c in report["columns"]]
            table_data=[headers]
            section_rows=[]
            for row in report["rows"]:
                if row.get("is_section"):
                    section_rows.append(len(table_data)); label=row.get("section") or row.get("account_name") or row.get("description") or "Section"; table_data.append([Paragraph(f"<b>{label}</b>",note_style)]+[""]*(len(headers)-1)); continue
                table_data.append([Paragraph(self._fmt(row.get(c["key"]),c.get("format")),note_style) for c in report["columns"]])
            widths=[doc.width/len(headers)]*len(headers)
            t=Table(table_data,repeatRows=1,colWidths=widths,hAlign="LEFT")
            style=[("BACKGROUND",(0,0),(-1,0),accent),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),0.25,line),("VALIGN",(0,0),(-1,-1),"TOP"),("FONTSIZE",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]
            for r in section_rows: style += [("SPAN",(0,r),(-1,r)),("BACKGROUND",(0,r),(-1,r),soft),("TEXTCOLOR",(0,r),(-1,r),dark)]
            t.setStyle(TableStyle(style)); story.append(t)

        if report.get("notes"):
            story += [Spacer(1,3*mm),Paragraph("Notes",section_style)] + [Paragraph(str(n),note_style) for n in report["notes"]]

        footer_text = appearance.get("footer") or f"Confidential — {report['business']['business_name']}"
        def footer(canvas, _doc):
            canvas.saveState(); canvas.setStrokeColor(line); canvas.line(doc.leftMargin,10*mm,page_size[0]-doc.rightMargin,10*mm); canvas.setFillColor(muted); canvas.setFont("Helvetica",7.5)
            canvas.drawString(doc.leftMargin,6.5*mm,footer_text)
            if appearance.get("show_generated_by",True): canvas.drawRightString(page_size[0]-doc.rightMargin,6.5*mm,f"Generated by {report['business'].get('generated_by') or 'SMEGROW'}")
            if appearance.get("page_numbers",True): canvas.drawCentredString(page_size[0]/2,6.5*mm,f"Page {canvas.getPageNumber()}")
            canvas.restoreState()
        doc.build(story,onFirstPage=footer,onLaterPages=footer);stream.seek(0);return stream


exporter=ReportExporter()
