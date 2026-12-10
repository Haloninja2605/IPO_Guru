from app import db


class PeerBenchmark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(
        db.Integer, db.ForeignKey("ipo_analyses.id"), nullable=False, index=True
    )
    company_name = db.Column(db.String(200), nullable=False)
    price_to_earnings = db.Column(db.Numeric(12, 4))
    price_to_book = db.Column(db.Numeric(12, 4))
    source_date = db.Column(db.Date)
    analysis = db.relationship("IPOAnalysis", back_populates="peer_benchmarks")
