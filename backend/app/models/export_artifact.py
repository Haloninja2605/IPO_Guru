from datetime import datetime, timezone

from app import db


class ExportArtifact(db.Model):
    __tablename__ = "export_artifacts"

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(
        db.Integer, db.ForeignKey("ipo_analyses.id"), nullable=False, index=True
    )
    artifact_type = db.Column(db.String(32), nullable=False)
    file_path = db.Column(db.String(512), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    analysis = db.relationship("IPOAnalysis", back_populates="exports")
