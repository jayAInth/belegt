"""
PDF Generator for professional B2B market research reports.
Uses ReportLab for PDF generation with professional formatting.
"""

import os
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional
import structlog

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    ListFlowable,
    ListItem,
    KeepTogether,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from models.workflow import ReportDocument, ReportSection, Source
from config import settings


logger = structlog.get_logger(__name__)


class PDFStyles:
    """Custom styles for professional B2B reports."""

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._add_custom_styles()

    def _add_custom_styles(self):
        """Add custom paragraph styles."""
        # Title style
        self.styles.add(ParagraphStyle(
            name='ReportTitle',
            parent=self.styles['Heading1'],
            fontSize=28,
            spaceAfter=30,
            textColor=colors.HexColor('#1a365d'),
            alignment=TA_CENTER,
        ))

        # Subtitle style
        self.styles.add(ParagraphStyle(
            name='ReportSubtitle',
            parent=self.styles['Normal'],
            fontSize=14,
            spaceAfter=20,
            textColor=colors.HexColor('#4a5568'),
            alignment=TA_CENTER,
        ))

        # Section heading
        self.styles.add(ParagraphStyle(
            name='SectionHeading',
            parent=self.styles['Heading1'],
            fontSize=18,
            spaceBefore=20,
            spaceAfter=12,
            textColor=colors.HexColor('#2c5282'),
            borderPadding=5,
        ))

        # Subsection heading
        self.styles.add(ParagraphStyle(
            name='SubsectionHeading',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceBefore=15,
            spaceAfter=8,
            textColor=colors.HexColor('#2d3748'),
        ))

        # Body text (justified)
        self.styles.add(ParagraphStyle(
            name='ReportBodyText',
            parent=self.styles['Normal'],
            fontSize=11,
            leading=16,
            spaceAfter=10,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor('#1a202c'),
        ))

        # Executive summary style
        self.styles.add(ParagraphStyle(
            name='ExecutiveSummary',
            parent=self.styles['Normal'],
            fontSize=12,
            leading=18,
            spaceAfter=12,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor('#2d3748'),
            borderColor=colors.HexColor('#e2e8f0'),
            borderWidth=1,
            borderPadding=10,
            backColor=colors.HexColor('#f7fafc'),
        ))

        # Quote style
        self.styles.add(ParagraphStyle(
            name='Quote',
            parent=self.styles['Normal'],
            fontSize=10,
            leading=14,
            leftIndent=30,
            rightIndent=30,
            spaceAfter=10,
            textColor=colors.HexColor('#4a5568'),
            fontName='Helvetica-Oblique',
        ))

        # Source reference style
        self.styles.add(ParagraphStyle(
            name='SourceRef',
            parent=self.styles['Normal'],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor('#718096'),
        ))

        # Footer style
        self.styles.add(ParagraphStyle(
            name='Footer',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#a0aec0'),
            alignment=TA_CENTER,
        ))

    def get(self, name: str) -> ParagraphStyle:
        """Get a style by name."""
        return self.styles[name]


class PDFGenerator:
    """
    Generates professional PDF reports from ReportDocument objects.
    Supports German formatting conventions and B2B styling.
    """

    def __init__(self):
        self.styles = PDFStyles()
        self.output_dir = Path(settings.pdf_output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Colors
        self.primary_color = colors.HexColor('#1a365d')
        self.secondary_color = colors.HexColor('#2c5282')
        self.accent_color = colors.HexColor('#3182ce')

    def generate(
        self,
        report: ReportDocument,
        output_path: Optional[str] = None,
    ) -> str:
        """
        Generate PDF from ReportDocument.

        Args:
            report: The report document to convert
            output_path: Optional output path (generated if not provided)

        Returns:
            Path to the generated PDF
        """
        if output_path is None:
            filename = f"report_{report.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            output_path = str(self.output_dir / filename)

        logger.info("Generating PDF", report_id=report.id, output_path=output_path)

        # Create PDF document
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2.5*cm,
            bottomMargin=2.5*cm,
        )

        # Build content
        story = []

        # Title page
        story.extend(self._build_title_page(report))
        story.append(PageBreak())

        # Table of contents
        story.extend(self._build_toc())
        story.append(PageBreak())

        # Executive summary
        if report.executive_summary:
            story.extend(self._build_executive_summary(report.executive_summary))
            story.append(PageBreak())

        # Main sections
        for section in report.sections:
            story.extend(self._build_section(section))

        # References
        if report.references:
            story.append(PageBreak())
            story.extend(self._build_references(report.references))

        # Glossary
        if report.glossary:
            story.append(PageBreak())
            story.extend(self._build_glossary(report.glossary))

        # Build PDF
        doc.build(
            story,
            onFirstPage=self._add_page_header_footer,
            onLaterPages=self._add_page_header_footer,
        )

        logger.info("PDF generated successfully", output_path=output_path)
        return output_path

    def _build_title_page(self, report: ReportDocument) -> List:
        """Build the title page."""
        elements = []

        # Add spacer for vertical centering
        elements.append(Spacer(1, 5*cm))

        # Title
        elements.append(Paragraph(
            report.title,
            self.styles.get('ReportTitle')
        ))

        # Subtitle
        if report.subtitle:
            elements.append(Paragraph(
                report.subtitle,
                self.styles.get('ReportSubtitle')
            ))

        elements.append(Spacer(1, 2*cm))

        # Date
        date_str = report.created_at.strftime('%d. %B %Y')
        elements.append(Paragraph(
            date_str,
            self.styles.get('ReportSubtitle')
        ))

        elements.append(Spacer(1, 1*cm))

        # Report info
        info_text = f"""
        <para align="center">
        <font size="10" color="#718096">
        Seiten: {report.total_pages} | Wörter: {report.total_words:,} | Version: {report.version}
        </font>
        </para>
        """
        elements.append(Paragraph(info_text, self.styles.get('Normal')))

        return elements

    def _build_toc(self) -> List:
        """Build table of contents."""
        elements = []

        elements.append(Paragraph(
            "Inhaltsverzeichnis",
            self.styles.get('SectionHeading')
        ))
        elements.append(Spacer(1, 0.5*cm))

        # TOC will be populated by ReportLab
        toc = TableOfContents()
        toc.levelStyles = [
            ParagraphStyle(
                name='TOCHeading1',
                fontSize=12,
                leading=16,
                leftIndent=0,
            ),
            ParagraphStyle(
                name='TOCHeading2',
                fontSize=10,
                leading=14,
                leftIndent=20,
            ),
        ]
        elements.append(toc)

        return elements

    def _build_executive_summary(self, summary: str) -> List:
        """Build executive summary section."""
        elements = []

        elements.append(Paragraph(
            "Executive Summary",
            self.styles.get('SectionHeading')
        ))
        elements.append(Spacer(1, 0.3*cm))

        # Split into paragraphs
        paragraphs = summary.split('\n\n')
        for para in paragraphs:
            if para.strip():
                elements.append(Paragraph(
                    para.strip(),
                    self.styles.get('ExecutiveSummary')
                ))

        return elements

    def _build_section(self, section: ReportSection) -> List:
        """Build a report section."""
        elements = []

        # Section heading
        elements.append(Paragraph(
            section.title,
            self.styles.get('SectionHeading')
        ))

        # Section content
        content_paragraphs = section.content.split('\n\n')
        for para in content_paragraphs:
            para = para.strip()
            if not para:
                continue

            # Check for markdown-style headers
            if para.startswith('### '):
                elements.append(Paragraph(
                    para[4:],
                    self.styles.get('SubsectionHeading')
                ))
            elif para.startswith('## '):
                elements.append(Paragraph(
                    para[3:],
                    self.styles.get('SubsectionHeading')
                ))
            # Check for bullet lists
            elif para.startswith('- ') or para.startswith('* '):
                items = para.split('\n')
                list_items = []
                for item in items:
                    item_text = item.lstrip('- *').strip()
                    if item_text:
                        list_items.append(ListItem(
                            Paragraph(item_text, self.styles.get('ReportBodyText')),
                            bulletColor=self.accent_color,
                        ))
                if list_items:
                    elements.append(ListFlowable(
                        list_items,
                        bulletType='bullet',
                        start='bulletchar',
                    ))
            # Check for numbered lists
            elif para[0].isdigit() and para[1:3] in ['. ', ') ']:
                items = para.split('\n')
                list_items = []
                for item in items:
                    item_text = item.lstrip('0123456789.) ').strip()
                    if item_text:
                        list_items.append(ListItem(
                            Paragraph(item_text, self.styles.get('ReportBodyText')),
                        ))
                if list_items:
                    elements.append(ListFlowable(
                        list_items,
                        bulletType='1',
                    ))
            else:
                # Regular paragraph
                elements.append(Paragraph(
                    self._format_text(para),
                    self.styles.get('ReportBodyText')
                ))

        # Add subsections
        for subsection in section.subsections:
            elements.extend(self._build_subsection(subsection))

        elements.append(Spacer(1, 0.5*cm))

        return elements

    def _build_subsection(self, section: ReportSection) -> List:
        """Build a subsection."""
        elements = []

        elements.append(Paragraph(
            section.title,
            self.styles.get('SubsectionHeading')
        ))

        paragraphs = section.content.split('\n\n')
        for para in paragraphs:
            if para.strip():
                elements.append(Paragraph(
                    self._format_text(para.strip()),
                    self.styles.get('ReportBodyText')
                ))

        return elements

    def _build_references(self, references: List[Source]) -> List:
        """Build references section."""
        elements = []

        elements.append(Paragraph(
            "Quellenverzeichnis",
            self.styles.get('SectionHeading')
        ))
        elements.append(Spacer(1, 0.3*cm))

        for i, ref in enumerate(references, 1):
            ref_text = f"[{i}] {ref.title}. {ref.domain}. "
            if ref.retrieved_at:
                ref_text += f"Abgerufen am {ref.retrieved_at.strftime('%d.%m.%Y')}. "
            ref_text += f"URL: {ref.url}"

            elements.append(Paragraph(
                ref_text,
                self.styles.get('SourceRef')
            ))
            elements.append(Spacer(1, 0.1*cm))

        return elements

    def _build_glossary(self, glossary: Dict[str, str]) -> List:
        """Build glossary section."""
        elements = []

        elements.append(Paragraph(
            "Glossar",
            self.styles.get('SectionHeading')
        ))
        elements.append(Spacer(1, 0.3*cm))

        # Create table for glossary
        data = [[
            Paragraph("<b>Begriff</b>", self.styles.get('ReportBodyText')),
            Paragraph("<b>Definition</b>", self.styles.get('ReportBodyText')),
        ]]

        for term, definition in sorted(glossary.items()):
            data.append([
                Paragraph(f"<b>{term}</b>", self.styles.get('ReportBodyText')),
                Paragraph(definition, self.styles.get('ReportBodyText')),
            ])

        table = Table(data, colWidths=[4*cm, 12*cm])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#edf2f7')),
            ('TEXTCOLOR', (0, 0), (-1, 0), self.primary_color),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ]))

        elements.append(table)

        return elements

    def _format_text(self, text: str) -> str:
        """Format text for PDF rendering."""
        # Escape special characters
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')

        # Convert markdown bold to ReportLab format
        import re
        text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
        text = re.sub(r'__(.+?)__', r'<b>\1</b>', text)

        # Convert markdown italic
        text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text)
        text = re.sub(r'_(.+?)_', r'<i>\1</i>', text)

        return text

    def _add_page_header_footer(self, canvas, doc):
        """Add header and footer to each page."""
        canvas.saveState()

        # Page number
        page_num = canvas.getPageNumber()

        # Footer
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(colors.HexColor('#a0aec0'))
        canvas.drawCentredString(
            A4[0] / 2,
            1.5*cm,
            f"Seite {page_num}"
        )

        # Header line (not on first page)
        if page_num > 1:
            canvas.setStrokeColor(colors.HexColor('#e2e8f0'))
            canvas.setLineWidth(0.5)
            canvas.line(2*cm, A4[1] - 2*cm, A4[0] - 2*cm, A4[1] - 2*cm)

        # Footer line
        canvas.line(2*cm, 2*cm, A4[0] - 2*cm, 2*cm)

        canvas.restoreState()

    def generate_from_state(
        self,
        workflow_state: Dict[str, Any],
    ) -> Optional[str]:
        """Generate PDF from workflow state dict."""
        report_data = workflow_state.get("report_document")
        if not report_data:
            logger.error("No report document in workflow state")
            return None

        # Reconstruct ReportDocument
        report = ReportDocument(**report_data)
        return self.generate(report)
