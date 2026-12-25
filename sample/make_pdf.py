"""Creates sample-health-policy.pdf from policy.md

Usage: python sample/make_pdf.py
"""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate

here = Path(__file__).parent
styles = getSampleStyleSheet()
styles["BodyText"].leading = 15
styles["BodyText"].spaceAfter = 10
kinds = {"# ": "Title", "## ": "Heading1", "### ": "Heading3"}


def footer(canvas, document):
    canvas.setFont("Helvetica", 8)
    canvas.drawString(72, 40, "Suraksha Sample Health Policy (made up, for testing only)")
    canvas.drawRightString(A4[0] - 72, 40, f"Page {document.page}")


story = []
for line in (here / "policy.md").read_text().splitlines():
    if not line:
        continue
    marker = next((m for m in kinds if line.startswith(m)), "")
    story.append(Paragraph(line[len(marker):], styles[kinds.get(marker, "BodyText")]))

pdf = SimpleDocTemplate(
    str(here / "sample-health-policy.pdf"), pagesize=A4, title="Suraksha Sample Health Policy", invariant=1
)
pdf.build(story, onFirstPage=footer, onLaterPages=footer)
