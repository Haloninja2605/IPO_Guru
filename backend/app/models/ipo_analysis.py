from datetime import datetime, timezone

from app import db


class IPOAnalysis(db.Model):
    __tablename__ = "ipo_analyses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    company_name = db.Column(db.String(200))
    segment = db.Column(db.String(32))
    rhp_filename = db.Column(db.String(255), nullable=False)
    price_band_floor = db.Column(db.Float)
    price_band_cap = db.Column(db.Float)
    lot_size = db.Column(db.Integer)
    celery_task_id = db.Column(db.String(128), index=True)
    status = db.Column(db.String(32), nullable=False, default="PENDING")
    result_payload = db.Column(db.JSON)
    short_term_verdict = db.Column(db.String(64))
    long_term_verdict = db.Column(db.String(64))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    owner = db.relationship("User", back_populates="analyses")
    financial_statements = db.relationship(
        "FinancialStatement", back_populates="analysis", lazy="select"
    )
    peer_benchmarks = db.relationship("PeerBenchmark", back_populates="analysis", lazy="select")
    exports = db.relationship("ExportArtifact", back_populates="analysis", lazy="select")

    def to_summary(self):
        price_floor = (
            f"{self.price_band_floor:g}"
            if self.price_band_floor is not None
            else "TBD"
        )
        price_cap = (
            f"{self.price_band_cap:g}"
            if self.price_band_cap is not None
            else "TBD"
        )
        return {
            "id": self.id,
            "company_name": self.company_name or self.rhp_filename,
            "segment": self.segment,
            "price_band": (
                f"₹{price_floor} - ₹{price_cap}"
                if self.price_band_floor is not None or self.price_band_cap is not None
                else "TBD"
            ),
            "status": self.status,
            "short_term_verdict": self.short_term_verdict,
            "long_term_verdict": self.long_term_verdict,
            "created_at": self.created_at.isoformat(),
        }
