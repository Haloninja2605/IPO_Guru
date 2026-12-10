from app import db
from app.models import ExportArtifact, FinancialStatement, IPOAnalysis, PeerBenchmark, User


def test_future_analysis_schema_relations(app, registered_user):
    user_id = registered_user["user"]["id"]
    user = db.session.get(User, user_id)
    analysis = IPOAnalysis(
        owner=user,
        rhp_filename="sample-rhp.pdf",
        segment="MAINBOARD",
        price_band_floor=100,
        price_band_cap=110,
        lot_size=10,
    )
    analysis.financial_statements.append(
        FinancialStatement(period="FY2025", period_type="annual", revenue=1000)
    )
    analysis.peer_benchmarks.append(
        PeerBenchmark(company_name="Listed peer", price_to_earnings=20)
    )
    analysis.exports.append(
        ExportArtifact(artifact_type="TXT_AUDIT", file_path="reports/audit.txt")
    )

    db.session.add(analysis)
    db.session.commit()

    saved = db.session.get(IPOAnalysis, analysis.id)
    assert saved.status == "PENDING"
    assert saved.owner.id == user_id
    assert len(saved.financial_statements) == 1
    assert len(saved.peer_benchmarks) == 1
    assert saved.exports[0].artifact_type == "TXT_AUDIT"
