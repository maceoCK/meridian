"""Export endpoints for data extraction."""

import json
import csv
import io
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.api.deps import get_db, get_current_api_key
from app.models.insight import Insight
from app.models.run import Run
from app.models.source import Source

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    from openpyxl import Workbook
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

router = APIRouter()


@router.get(
    "/insights/json",
    summary="Export Insights as JSON",
    description="Export insights to JSON format"
)
async def export_insights_json(
    run_id: Optional[UUID] = Query(None, description="Filter by run ID"),
    category: Optional[str] = Query(None, description="Filter by category"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> Response:
    """Export insights as JSON."""
    query = select(Insight)
    
    if run_id:
        query = query.where(Insight.run_id == str(run_id))
    if category:
        query = query.where(Insight.category == category)
    
    insights = db.execute(query).scalars().all()
    
    data = [
        {
            "id": str(insight.id),
            "title": insight.title,
            "category": insight.category,
            "content": insight.content,
            "confidence_score": insight.confidence_score,
            "priority": insight.priority,
            "tags": insight.tags,
            "metadata": insight.extra_metadata,
            "created_at": insight.created_at.isoformat(),
        }
        for insight in insights
    ]
    
    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=insights_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        }
    )


@router.get(
    "/insights/csv",
    summary="Export Insights as CSV",
    description="Export insights to CSV format"
)
async def export_insights_csv(
    run_id: Optional[UUID] = Query(None, description="Filter by run ID"),
    category: Optional[str] = Query(None, description="Filter by category"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> StreamingResponse:
    """Export insights as CSV."""
    query = select(Insight)
    
    if run_id:
        query = query.where(Insight.run_id == str(run_id))
    if category:
        query = query.where(Insight.category == category)
    
    insights = db.execute(query).scalars().all()
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        "ID", "Title", "Category", "Content", "Confidence Score",
        "Priority", "Tags", "Created At"
    ])
    
    # Write data
    for insight in insights:
        writer.writerow([
            str(insight.id),
            insight.title,
            insight.category,
            insight.content,
            insight.confidence_score,
            insight.priority,
            "|".join(insight.tags) if insight.tags else "",
            insight.created_at.isoformat()
        ])
    
    output.seek(0)
    
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode('utf-8')),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=insights_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        }
    )


@router.get(
    "/insights/pdf",
    summary="Export Insights as PDF",
    description="Export insights to PDF format"
)
async def export_insights_pdf(
    run_id: Optional[UUID] = Query(None, description="Filter by run ID"),
    category: Optional[str] = Query(None, description="Filter by category"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> StreamingResponse:
    """Export insights as PDF."""
    if not REPORTLAB_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="PDF export not available. Please install reportlab."
        )
    
    query = select(Insight)
    
    if run_id:
        query = query.where(Insight.run_id == str(run_id))
    if category:
        query = query.where(Insight.category == category)
    
    insights = db.execute(query).scalars().all()
    
    # Create PDF in memory
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Add title
    title = Paragraph("Meridian AI Insights Report", styles['Title'])
    story.append(title)
    story.append(Spacer(1, 12))
    
    # Add generation date
    date_para = Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal'])
    story.append(date_para)
    story.append(Spacer(1, 12))
    
    # Add insights
    for insight in insights:
        # Insight title
        insight_title = Paragraph(f"<b>{insight.title}</b>", styles['Heading2'])
        story.append(insight_title)
        
        # Metadata
        metadata = Paragraph(
            f"Category: {insight.category} | Priority: {insight.priority} | Confidence: {insight.confidence_score:.2f}",
            styles['Normal']
        )
        story.append(metadata)
        story.append(Spacer(1, 6))
        
        # Content
        content = Paragraph(insight.content, styles['Normal'])
        story.append(content)
        
        # Tags
        if insight.tags:
            tags = Paragraph(f"Tags: {', '.join(insight.tags)}", styles['Normal'])
            story.append(tags)
        
        story.append(Spacer(1, 12))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=insights_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        }
    )


@router.get(
    "/insights/excel",
    summary="Export Insights as Excel",
    description="Export insights to Excel format"
)
async def export_insights_excel(
    run_id: Optional[UUID] = Query(None, description="Filter by run ID"),
    category: Optional[str] = Query(None, description="Filter by category"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> StreamingResponse:
    """Export insights as Excel."""
    if not OPENPYXL_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Excel export not available. Please install openpyxl."
        )
    
    query = select(Insight)
    
    if run_id:
        query = query.where(Insight.run_id == str(run_id))
    if category:
        query = query.where(Insight.category == category)
    
    insights = db.execute(query).scalars().all()
    
    # Create Excel workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Insights"
    
    # Add headers
    headers = ["ID", "Title", "Category", "Content", "Confidence Score", "Priority", "Tags", "Created At"]
    ws.append(headers)
    
    # Add data
    for insight in insights:
        ws.append([
            str(insight.id),
            insight.title,
            insight.category,
            insight.content,
            insight.confidence_score,
            insight.priority,
            "|".join(insight.tags) if insight.tags else "",
            insight.created_at.isoformat()
        ])
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Save to buffer
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=insights_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        }
    )


@router.get(
    "/runs/json",
    summary="Export Runs as JSON",
    description="Export pipeline runs to JSON format"
)
async def export_runs_json(
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    db: Session = Depends(get_db),
    api_key: str = Depends(get_current_api_key),
) -> Response:
    """Export runs as JSON."""
    query = select(Run)
    
    if status_filter:
        query = query.where(Run.status == status_filter)
    
    runs = db.execute(query).scalars().all()
    
    data = [
        {
            "id": str(run.id),
            "status": run.status,
            "created_at": run.created_at.isoformat(),
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "configuration": run.configuration,
            "results_summary": run.results_summary,
            "error_message": run.error_message,
        }
        for run in runs
    ]
    
    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=runs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        }
    )