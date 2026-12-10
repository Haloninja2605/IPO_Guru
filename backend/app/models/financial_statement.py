from app import db


class FinancialStatement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(
        db.Integer, db.ForeignKey("ipo_analyses.id"), nullable=False, index=True
    )
    period = db.Column(db.String(20), nullable=False)
    period_type = db.Column(db.String(20), nullable=False)
    revenue = db.Column(db.Numeric(20, 2))
    pat = db.Column(db.Numeric(20, 2))
    cfo = db.Column(db.Numeric(20, 2))
    total_assets = db.Column(db.Numeric(20, 2))
    total_debt = db.Column(db.Numeric(20, 2))
    analysis = db.relationship("IPOAnalysis", back_populates="financial_statements")
