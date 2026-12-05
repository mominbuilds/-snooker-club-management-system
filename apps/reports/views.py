from datetime import date, datetime, time, timedelta
from collections import defaultdict

from django.contrib import messages
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.http import HttpResponse
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether
)

from apps.accounts.roles import admin_required
from apps.billing.models import Bill, Discount, Payment
from apps.play.models import Frame
from apps.tables.models import PlayTable


def _parse_report_dates(request):
    today = timezone.localdate()
    raw_from = request.GET.get("from_date", "").strip()
    raw_to = request.GET.get("to_date", "").strip()

    try:
        from_date = date.fromisoformat(raw_from) if raw_from else today
    except ValueError:
        from_date = today
        messages.error(request, "The start date is invalid.")

    try:
        to_date = date.fromisoformat(raw_to) if raw_to else today
    except ValueError:
        to_date = today
        messages.error(request, "The end date is invalid.")

    if from_date > to_date:
        messages.error(request, "The start date cannot be later than the end date.")
        from_date = to_date = today

    tz = timezone.get_current_timezone()
    start_at = timezone.make_aware(
        datetime.combine(from_date, time.min), tz
    )
    end_at = timezone.make_aware(
        datetime.combine(to_date + timedelta(days=1), time.min), tz
    )

    return from_date, to_date, start_at, end_at


def _overlap_seconds(start_a, end_a, start_b, end_b):
    start = max(start_a, start_b)
    end = min(end_a, end_b)
    return max(0, int((end - start).total_seconds()))


def _format_minutes(total_minutes):
    total_minutes = max(0, int(total_minutes))
    hours, minutes = divmod(total_minutes, 60)
    return {
        "hours": hours,
        "minutes": minutes,
        "display": f"{hours}h {minutes}m",
    }


def _calculate_table_report(table, start_at, end_at):
    now = timezone.now()

    days = list(
        table.days.filter(
            opened_at__lt=end_at
        ).filter(
            closed_at__isnull=True
        ) | table.days.filter(
            opened_at__lt=end_at,
            closed_at__gt=start_at,
        )
    )

    working_seconds = 0
    day_bounds = {}

    for day in days:
        day_end = day.closed_at or now
        if day_end > end_at:
            day_end = end_at

        day_start = max(day.opened_at, start_at)
        if day_end > day_start:
            working_seconds += int((day_end - day_start).total_seconds())
            day_bounds[day.pk] = (day.opened_at, day_end)

    frames = Frame.objects.filter(
        table_day__table=table,
        started_at__lt=end_at,
    ).filter(
        ended_at__isnull=True
    ) | Frame.objects.filter(
        table_day__table=table,
        started_at__lt=end_at,
        ended_at__gt=start_at,
    )

    booked_seconds = 0
    completed_games = 0
    quit_games = 0

    for frame in frames.select_related("table_day"):
        bounds = day_bounds.get(frame.table_day_id)
        if not bounds:
            continue

        day_start, day_end = bounds
        frame_end = frame.ended_at or now

        clipped_start = max(frame.started_at, start_at, day_start)
        clipped_end = min(frame_end, end_at, day_end)

        if clipped_end > clipped_start:
            booked_seconds += int(
                (clipped_end - clipped_start).total_seconds()
            )

        started_local_date = timezone.localtime(frame.started_at).date()
        if start_at <= frame.started_at < end_at:
            if frame.status == Frame.Status.COMPLETED:
                completed_games += 1
            elif frame.status == Frame.Status.QUIT:
                quit_games += 1

    working_minutes = working_seconds // 60
    booked_minutes = booked_seconds // 60
    free_minutes = max(0, working_minutes - booked_minutes)

    bills = list(
        Bill.objects.filter(
            table_day__table=table,
            created_at__gte=start_at,
            created_at__lt=end_at,
        ).prefetch_related("payments")
    )

    original_charges = sum(bill.subtotal for bill in bills)
    bill_discounts = sum(bill.discount_amount for bill in bills)
    net_billed = sum(bill.final_amount for bill in bills)
    outstanding = sum(bill.balance for bill in bills)

    payments = Payment.objects.filter(
        bill__table_day__table=table,
        received_at__gte=start_at,
        received_at__lt=end_at,
    )

    cash_received = sum(
        payment.amount for payment in payments
        if payment.method == Payment.Method.CASH
    )
    online_received = sum(
        payment.amount for payment in payments
        if payment.method != Payment.Method.CASH
    )

    discounts = Discount.objects.filter(
        bill__table_day__table=table,
        given_at__gte=start_at,
        given_at__lt=end_at,
    )

    discount_count = discounts.count()
    discount_amount = sum(item.amount for item in discounts)

    daily_totals = defaultdict(int)
    for bill in bills:
        local_date = timezone.localtime(bill.created_at).date()
        daily_totals[local_date] += bill.final_amount

    daily_earnings = [
        {"date": day, "amount": amount}
        for day, amount in sorted(daily_totals.items())
    ]

    return {
        "table": table,
        "original_charges": original_charges,
        "bill_discounts": bill_discounts,
        "net_billed": net_billed,
        "cash_received": cash_received,
        "online_received": online_received,
        "total_received": cash_received + online_received,
        "outstanding": outstanding,
        "working": _format_minutes(working_minutes),
        "booked": _format_minutes(booked_minutes),
        "free": _format_minutes(free_minutes),
        "completed_games": completed_games,
        "quit_games": quit_games,
        "discount_count": discount_count,
        "discount_amount": discount_amount,
        "daily_earnings": daily_earnings,
    }


def _build_combined_report_data(from_date, to_date, start_at, end_at):
    tables = PlayTable.objects.all().order_by("sort_order", "name")
    table_reports = [
        _calculate_table_report(table, start_at, end_at)
        for table in tables
    ]

    total_fields = [
        "original_charges", "bill_discounts", "net_billed",
        "cash_received", "online_received", "total_received",
        "outstanding", "completed_games", "quit_games",
        "discount_count", "discount_amount",
    ]

    totals = {field: 0 for field in total_fields}
    working_minutes = booked_minutes = free_minutes = 0
    daily_totals = defaultdict(int)

    for report in table_reports:
        for field in total_fields:
            totals[field] += report[field]

        for key in ("working", "booked", "free"):
            minutes = report[key]["hours"] * 60 + report[key]["minutes"]
            if key == "working":
                working_minutes += minutes
            elif key == "booked":
                booked_minutes += minutes
            else:
                free_minutes += minutes

        for item in report["daily_earnings"]:
            daily_totals[item["date"]] += item["amount"]

    totals["working"] = _format_minutes(working_minutes)
    totals["booked"] = _format_minutes(booked_minutes)
    totals["free"] = _format_minutes(free_minutes)

    daily_earnings = [
        {"date": day, "amount": amount}
        for day, amount in sorted(daily_totals.items())
    ]

    return {
        "reports": table_reports,
        "totals": totals,
        "daily_earnings": daily_earnings,
        "from_date": from_date,
        "to_date": to_date,
    }


@admin_required
def combined_report(request):
    from_date, to_date, start_at, end_at = _parse_report_dates(request)

    context = _build_combined_report_data(
        from_date, to_date, start_at, end_at
    )

    return render(request, "reports/combined_report.html", context)


@admin_required
def combined_report_pdf(request):
    from xml.sax.saxutils import escape

    from_date, to_date, start_at, end_at = _parse_report_dates(request)
    context = _build_combined_report_data(
        from_date, to_date, start_at, end_at
    )

    reports = context["reports"]
    totals = context["totals"]
    daily_earnings = context["daily_earnings"]

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=20 * mm,
        bottomMargin=16 * mm,
        title="Snooker Club Combined Report",
        author="Snooker Club",
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ClubTitle",
        parent=styles["Title"],
        fontSize=21,
        textColor=colors.HexColor("#174D32"),
        alignment=TA_CENTER,
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#64766A"),
        alignment=TA_CENTER,
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="ReportSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#174D32"),
        spaceBefore=12,
        spaceAfter=7,
    ))

    styles.add(ParagraphStyle(
        name="ReportCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9,
    ))

    def money(value):
        return "Rs. {:,.0f}".format(value or 0)

    def duration(value):
        return "{}h {}m".format(
            value["hours"], value["minutes"]
        )

    def make_table(data, widths):
        table = Table(data, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#174D32")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E4DA")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#F2F7F3")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return table

    def draw_page(canvas, document):
        canvas.saveState()
        page_width, page_height = landscape(A4)

        canvas.setStrokeColor(colors.HexColor("#D7E5DA"))
        canvas.line(
            12 * mm, page_height - 13 * mm,
            page_width - 12 * mm, page_height - 13 * mm
        )

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64766A"))
        canvas.drawString(
            12 * mm, 9 * mm, "Snooker Club | Combined Report"
        )
        canvas.drawRightString(
            page_width - 12 * mm, 9 * mm,
            "Page {}".format(document.page)
        )
        canvas.restoreState()

    story = [
        Paragraph("SNOOKER CLUB", styles["ClubTitle"]),
        Paragraph(
            "FINAL COMBINED FINANCIAL &amp; OPERATIONAL REPORT",
            styles["ReportSubtitle"]
        ),
        Paragraph(
            "Report Period: {} to {}".format(
                from_date.strftime("%d %b %Y"),
                to_date.strftime("%d %b %Y"),
            ),
            styles["ReportSubtitle"]
        ),
        Spacer(1, 8),
    ]

    # Combined financial summary
    story.append(Paragraph(
        "Combined Financial Summary", styles["ReportSection"]
    ))

    story.append(make_table([
        [
            "Original Charges", "Bill Discounts", "Net Billed",
            "Cash Received", "Online Received", "Total Received",
            "Outstanding", "Discounts Given",
        ],
        [
            money(totals["original_charges"]),
            money(totals["bill_discounts"]),
            money(totals["net_billed"]),
            money(totals["cash_received"]),
            money(totals["online_received"]),
            money(totals["total_received"]),
            money(totals["outstanding"]),
            money(totals["discount_amount"]),
        ],
    ], [34 * mm, 32 * mm, 32 * mm, 32 * mm,
        32 * mm, 32 * mm, 32 * mm, 32 * mm]))

    # Combined operational summary
    story.append(Paragraph(
        "Combined Operational Performance", styles["ReportSection"]
    ))

    story.append(make_table([
        [
            "Working Time", "Booked Time", "Free Time",
            "Completed Games", "Quit Games", "Discount Count",
        ],
        [
            duration(totals["working"]),
            duration(totals["booked"]),
            duration(totals["free"]),
            str(totals["completed_games"]),
            str(totals["quit_games"]),
            str(totals["discount_count"]),
        ],
    ], [45 * mm, 45 * mm, 45 * mm, 45 * mm, 45 * mm, 45 * mm]))

    # Financial breakdown
    story.append(Paragraph(
        "Financial Breakdown — All Tables & Private Room",
        styles["ReportSection"]
    ))

    financial_rows = [[
        "Location", "Original Charges", "Bill Discounts",
        "Net Billed", "Cash Received", "Online Received",
        "Total Received", "Outstanding",
    ]]

    for report in reports:
        financial_rows.append([
            Paragraph(escape(str(report["table"].name)), styles["ReportCell"]),
            money(report["original_charges"]),
            money(report["bill_discounts"]),
            money(report["net_billed"]),
            money(report["cash_received"]),
            money(report["online_received"]),
            money(report["total_received"]),
            money(report["outstanding"]),
        ])

    financial_rows.append([
        "CLUB TOTAL",
        money(totals["original_charges"]),
        money(totals["bill_discounts"]),
        money(totals["net_billed"]),
        money(totals["cash_received"]),
        money(totals["online_received"]),
        money(totals["total_received"]),
        money(totals["outstanding"]),
    ])

    story.append(make_table(
        financial_rows,
        [32 * mm, 34 * mm, 32 * mm, 32 * mm,
         32 * mm, 32 * mm, 34 * mm, 32 * mm],
    ))

    # Operational breakdown
    story.append(Paragraph(
        "Operational Breakdown — All Tables & Private Room",
        styles["ReportSection"]
    ))

    operational_rows = [[
        "Location", "Working Time", "Booked Time", "Free Time",
        "Completed Games", "Quit Games", "Discount Count",
        "Discount Amount",
    ]]

    for report in reports:
        operational_rows.append([
            Paragraph(escape(str(report["table"].name)), styles["ReportCell"]),
            duration(report["working"]),
            duration(report["booked"]),
            duration(report["free"]),
            str(report["completed_games"]),
            str(report["quit_games"]),
            str(report["discount_count"]),
            money(report["discount_amount"]),
        ])

    operational_rows.append([
        "CLUB TOTAL",
        duration(totals["working"]),
        duration(totals["booked"]),
        duration(totals["free"]),
        str(totals["completed_games"]),
        str(totals["quit_games"]),
        str(totals["discount_count"]),
        money(totals["discount_amount"]),
    ])

    story.append(make_table(
        operational_rows,
        [32 * mm, 32 * mm, 32 * mm, 32 * mm,
         34 * mm, 28 * mm, 30 * mm, 34 * mm],
    ))

    # Daily combined earnings
    story.append(Paragraph(
        "Daily Combined Earnings", styles["ReportSection"]
    ))

    daily_rows = [["Date", "Combined Earnings"]]

    for item in daily_earnings:
        daily_rows.append([
            item["date"].strftime("%d %b %Y"),
            money(item["amount"]),
        ])

    if not daily_earnings:
        daily_rows.append(["No earnings recorded for this period", "-"])

    story.append(make_table(daily_rows, [75 * mm, 75 * mm]))

    doc.build(
        story,
        onFirstPage=draw_page,
        onLaterPages=draw_page,
    )

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/pdf",
    )
    response["Content-Disposition"] = (
        'attachment; filename="snooker-club-combined-report-'
        '{}-to-{}.pdf"'.format(from_date, to_date)
    )

    return response

@admin_required
def sales_reports(request):
    tables = PlayTable.objects.all().order_by("sort_order", "name")
    return render(request, "reports/sales_reports.html", {
        "tables": tables,
    })


@admin_required
def table_report(request, pk):
    table = get_object_or_404(PlayTable, pk=pk)
    from_date, to_date, start_at, end_at = _parse_report_dates(request)

    report = _calculate_table_report(table, start_at, end_at)

    return render(request, "reports/table_report.html", {
        "report": report,
        "table": table,
        "from_date": from_date,
        "to_date": to_date,
    })
