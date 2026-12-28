
from pathlib import Path
from datetime import datetime
from collections import Counter
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

from database import (
    get_all_sessions,
    get_session_warnings
)


BASE_DIR = Path(__file__).resolve().parent

PDF_DIR = BASE_DIR / "reports" / "pdf"

PDF_DIR.mkdir(
    parents=True,
    exist_ok=True
)

NAVY = colors.HexColor("#0F172A")
BLUE = colors.HexColor("#2563EB")
LIGHT_BLUE = colors.HexColor("#EFF6FF")
GRAY = colors.HexColor("#64748B")
LIGHT_GRAY = colors.HexColor("#F1F5F9")
GREEN = colors.HexColor("#15803D")
RED = colors.HexColor("#B91C1C")


def format_duration(seconds):

    seconds = max(0, int(seconds or 0))

    hours, remainder = divmod(
        seconds, 3600
    )

    minutes, seconds = divmod(
        remainder, 60
    )

    return (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{seconds:02d}"
    )


def page_footer(canvas, document):

    canvas.saveState()

    width, height = A4

    canvas.setStrokeColor(GRAY)

    canvas.line(
        36, 42,
        width - 36, 42
    )

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRAY)

    canvas.drawString(
        36,
        29,
        "AI Exam Monitor | Confidential"
    )

    canvas.drawRightString(
        width - 36,
        29,
        f"Page {document.page}"
    )

    canvas.restoreState()


def generate_pdf_report(session_id):

    sessions = get_all_sessions()

    session = next(
        (
            item for item in sessions
            if item["session_id"] == session_id
        ),
        None
    )

    if session is None:

        raise ValueError(
            "Examination session not found."
        )

    if session["status"] == "Running":

        raise ValueError(
            "Stop the examination before "
            "generating the PDF report."
        )

    warnings = get_session_warnings(
        session_id
    )

    counts = Counter(
        record["event_name"]
        for record in warnings
    )

    total_warnings = len(warnings)

    head_warnings = sum(
        counts[event]
        for event in [
            "Looking Left",
            "Looking Right",
            "Looking Up",
            "Looking Down"
        ]
    )

    eye_warnings = sum(
        counts[event]
        for event in [
            "Eyes Looking Left",
            "Eyes Looking Right",
            "Eyes Looking Up",
            "Eyes Looking Down"
        ]
    )

    phone_warnings = counts[
        "Mobile Phone Detected"
    ]

    missing_warnings = counts[
        "Face Missing"
    ]

    multiple_warnings = counts[
        "Multiple Persons Detected"
    ]

    # PDF FILE PATH

    filename = (
        f"Exam_Report_{session_id}.pdf"
    )

    pdf_path = PDF_DIR / filename

    document = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=55,
        title="AI Examination Monitoring Report",
        author="AI Exam Monitor"
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=27,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=10
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportSubtitle",
            fontName="Helvetica",
            fontSize=11,
            leading=15,
            textColor=GRAY,
            alignment=TA_CENTER,
            spaceAfter=15
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=BLUE,
            spaceBefore=12,
            spaceAfter=8,
            keepWithNext=True
        )
    )

    styles.add(
        ParagraphStyle(
            name="CellText",
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=NAVY
        )
    )

    styles.add(
        ParagraphStyle(
            name="HeaderCell",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.white
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReviewNote",
            fontName="Helvetica",
            fontSize=10,
            leading=15,
            textColor=NAVY,
            spaceAfter=8
        )
    )

    def cell(value):

        return Paragraph(
            escape(str(value)),
            styles["CellText"]
        )

    def header(value):

        return Paragraph(
            escape(str(value)),
            styles["HeaderCell"]
        )

    elements = []

    # REPORT HEADER

    elements.append(
        Paragraph(
            "AI EXAM MONITOR",
            styles["ReportTitle"]
        )
    )

    elements.append(
        Paragraph(
            "Examination Monitoring Report",
            styles["ReportSubtitle"]
        )
    )

    elements.append(
        Paragraph(
            "1. Student and Examination Details",
            styles["SectionTitle"]
        )
    )

    # STUDENT DETAILS

    details = [

        [
            cell("Student Name"),
            cell(session["student_name"])
        ],

        [
            cell("Registration Number"),
            cell(session["registration_number"])
        ],

        [
            cell("Examination Name"),
            cell(session["exam_name"])
        ],

        [
            cell("Session ID"),
            cell(session_id)
        ],

        [
            cell("Start Time"),
            cell(session["start_time"])
        ],

        [
            cell("End Time"),
            cell(
                session["end_time"]
                or "Not available"
            )
        ],

        [
            cell("Exam Duration"),
            cell(
                format_duration(
                    session["duration_seconds"]
                )
            )
        ],

        [
            cell("Session Status"),
            cell(session["status"])
        ],

        [
            cell("Report Generated"),
            cell(
                datetime.now().strftime(
                    "%d-%m-%Y %H:%M:%S"
                )
            )
        ]
    ]

    details_table = Table(
        details,
        colWidths=[155, 365]
    )

    details_table.setStyle(
        TableStyle([

            (
                "BACKGROUND",
                (0, 0), (0, -1),
                LIGHT_BLUE
            ),

            (
                "BACKGROUND",
                (1, 0), (1, -1),
                colors.white
            ),

            (
                "GRID",
                (0, 0), (-1, -1),
                0.4, LIGHT_GRAY
            ),

            (
                "VALIGN",
                (0, 0), (-1, -1),
                "TOP"
            ),

            (
                "TOPPADDING",
                (0, 0), (-1, -1), 7
            ),

            (
                "BOTTOMPADDING",
                (0, 0), (-1, -1), 7
            )
        ])
    )

    elements.append(details_table)

    # WARNING SUMMARY

    elements.append(
        Paragraph(
            "2. Warning Summary",
            styles["SectionTitle"]
        )
    )

    summary = [

        [
            header("Warning Category"),
            header("Count")
        ],

        [
            cell("Head Movement"),
            cell(head_warnings)
        ],

        [
            cell("Eye Movement"),
            cell(eye_warnings)
        ],

        [
            cell("Mobile Phone Detection"),
            cell(phone_warnings)
        ],

        [
            cell("Missing Face"),
            cell(missing_warnings)
        ],

        [
            cell("Multiple Faces"),
            cell(multiple_warnings)
        ],

        [
            cell("Other Events"),
            cell(
                total_warnings
                - head_warnings
                - eye_warnings
                - phone_warnings
                - missing_warnings
                - multiple_warnings
            )
        ],

        [
            cell("Total Warnings"),
            cell(total_warnings)
        ]
    ]

    summary_table = Table(
        summary,
        colWidths=[390, 130],
        repeatRows=1
    )

    summary_table.setStyle(
        TableStyle([

            (
                "BACKGROUND",
                (0, 0), (-1, 0),
                NAVY
            ),

            (
                "ROWBACKGROUNDS",
                (0, 1), (-1, -2),
                [colors.white, LIGHT_GRAY]
            ),

            (
                "BACKGROUND",
                (0, -1), (-1, -1),
                LIGHT_BLUE
            ),

            (
                "GRID",
                (0, 0), (-1, -1),
                0.4, LIGHT_GRAY
            ),

            (
                "VALIGN",
                (0, 0), (-1, -1),
                "MIDDLE"
            ),

            (
                "TOPPADDING",
                (0, 0), (-1, -1), 7
            ),

            (
                "BOTTOMPADDING",
                (0, 0), (-1, -1), 7
            )
        ])
    )

    elements.append(summary_table)

    # MONITORING RESULT

    elements.append(
        Paragraph(
            "3. Monitoring Result",
            styles["SectionTitle"]
        )
    )

    if total_warnings == 0:

        result = (
            "No automated warnings recorded."
        )

        result_color = GREEN

    else:

        result = (
            "Automated warnings recorded. "
            "Human review required."
        )

        result_color = RED

    result_style = ParagraphStyle(
        name="ResultStyle",
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=17,
        textColor=result_color
    )

    elements.append(
        Paragraph(
            result,
            result_style
        )
    )

    elements.append(Spacer(1, 8))

    elements.append(
        Paragraph(
            "Automated warnings are observations "
            "and do not establish that cheating "
            "occurred. The absence of warnings "
            "does not establish that no cheating "
            "occurred. A qualified examiner must "
            "review the records and circumstances.",
            styles["ReviewNote"]
        )
    )

    # DETAILED WARNING HISTORY

    elements.append(
        Paragraph(
            "4. Detailed Warning History",
            styles["SectionTitle"]
        )
    )

    if not warnings:

        elements.append(
            Paragraph(
                "No warnings were recorded "
                "during this examination session.",
                styles["ReviewNote"]
            )
        )

    else:

        warning_data = [

            [
                header("No."),
                header("Event"),
                header("Timestamp"),
                header("Duration at Alert")
            ]
        ]

        for record in warnings:

            warning_data.append([

                cell(
                    record["warning_number"]
                ),

                cell(
                    record["event_name"]
                ),

                cell(
                    record["event_time"]
                    .replace("T", " ")
                ),

                cell(
                    f"{record['duration_seconds']:.2f}s"
                )
            ])

        warning_table = Table(
            warning_data,
            colWidths=[40, 220, 155, 105],
            repeatRows=1
        )

        warning_table.setStyle(
            TableStyle([

                (
                    "BACKGROUND",
                    (0, 0), (-1, 0),
                    NAVY
                ),

                (
                    "ROWBACKGROUNDS",
                    (0, 1), (-1, -1),
                    [colors.white, LIGHT_GRAY]
                ),

                (
                    "GRID",
                    (0, 0), (-1, -1),
                    0.4, LIGHT_GRAY
                ),

                (
                    "VALIGN",
                    (0, 0), (-1, -1),
                    "TOP"
                ),

                (
                    "TOPPADDING",
                    (0, 0), (-1, -1), 6
                ),

                (
                    "BOTTOMPADDING",
                    (0, 0), (-1, -1), 6
                )
            ])
        )

        elements.append(warning_table)

    # EXAMINER REVIEW

    elements.append(
        Paragraph(
            "5. Examiner Review",
            styles["SectionTitle"]
        )
    )

    elements.append(
        Paragraph(
            "Examiner Name: "
            "_______________________________",
            styles["ReviewNote"]
        )
    )

    elements.append(
        Paragraph(
            "Review Comments: "
            "_____________________________",
            styles["ReviewNote"]
        )
    )

    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            "Signature: ____________________"
            "    Date: ______________",
            styles["ReviewNote"]
        )
    )

    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            "Confidential examination record. "
            "For authorized personnel only.",
            styles["ReviewNote"]
        )
    )

    # GENERATE PDF

    document.build(
        elements,
        onFirstPage=page_footer,
        onLaterPages=page_footer
    )

    print("=" * 50)
    print("PDF REPORT GENERATED SUCCESSFULLY")
    print("=" * 50)
    print(f"Student: {session['student_name']}")
    print(f"Exam: {session['exam_name']}")
    print(f"Total Warnings: {total_warnings}")
    print(f"PDF Location: {pdf_path}")
    print("=" * 50)

    return pdf_path


if __name__ == "__main__":

    import os

    sessions = [
        session
        for session in get_all_sessions()
        if session["status"] != "Running"
    ]

    if not sessions:

        print(
            "No completed or stopped examination "
            "sessions found."
        )

        print(
            "Please run gui.py and finish "
            "an examination first."
        )

    else:

        print("\nAVAILABLE EXAM SESSIONS")
        print("=" * 50)

        for index, session in enumerate(
            sessions, start=1
        ):

            print(
                f"{index}. "
                f"{session['student_name']} | "
                f"{session['exam_name']} | "
                f"{session['start_time']} | "
                f"Warnings: "
                f"{session['total_warnings']}"
            )

        try:

            choice = int(
                input("\nSelect exam number: ")
            )

            if 1 <= choice <= len(sessions):

                selected = sessions[choice - 1]

                path = generate_pdf_report(
                    selected["session_id"]
                )

                os.startfile(str(path))

            else:

                print("Invalid exam number.")

        except Exception as error:

            print(f"Error: {error}")
