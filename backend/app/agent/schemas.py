from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class OfferMetadata(StrictModel):
    company_name: str = Field(min_length=1, max_length=200)
    cin: str = "Not Disclosed"
    segment: Literal["MAINBOARD", "SME"]
    face_value: float = Field(default=10.0, gt=0)
    price_floor: float = Field(gt=0)
    price_cap: float = Field(gt=0)
    lot_size: int = Field(gt=0)
    pre_issue_shares: int = Field(gt=0)
    fresh_issue_shares: int = Field(ge=0)
    ofs_shares: int = Field(default=0, ge=0)
    promoter_pre_holding_pct: float = Field(default=0.0, ge=0, le=100)
    promoter_post_holding_pct: float = Field(default=0.0, ge=0, le=100)
    promoter_waca_inr: float | None = Field(default=None, gt=0)
    objects_debt_repayment_cr: float = Field(default=0.0, ge=0)
    objects_capex_cr: float = Field(default=0.0, ge=0)
    objects_working_capital_cr: float = Field(default=0.0, ge=0)
    objects_gcp_cr: float = Field(default=0.0, ge=0)
    new_sanctioned_project_debt_cr: float = Field(default=0.0, ge=0)
    estimated_issue_expenses_cr: float = Field(default=0.0, ge=0)
    monitoring_agency: str | None = None
    sebi_vetting_route: str = "Reg 6(1)"
    page_citations: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_price_band(self):
        if self.price_floor > self.price_cap:
            raise ValueError("price_floor cannot exceed price_cap.")
        if any(page < 1 for page in self.page_citations.values()):
            raise ValueError("page citations must use 1-indexed positive page numbers.")
        return self


class FinancialPeriod(StrictModel):
    period_label: str = Field(min_length=1, max_length=32)
    months: int = Field(default=12, ge=1, le=12)
    revenue_cr: float
    ebitda_cr: float
    other_income_cr: float = 0.0
    non_operating_other_income_cr: float = 0.0
    finance_cost_cr: float = 0.0
    depreciation_cr: float = 0.0
    pat_cr: float
    cfo_cr: float
    net_worth_cr: float
    total_debt_cr: float
    is_peak_season_stub: bool = False


class PeerCompany(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    revenue_cr: float
    pe_ratio: float | None = Field(default=None, gt=0)
    pb_ratio: float | None = Field(default=None, gt=0)
    roe_pct: float | None = None


class ExtractedRHPData(StrictModel):
    offer: OfferMetadata
    financials: list[FinancialPeriod] = Field(min_length=1)
    peers: list[PeerCompany] = Field(default_factory=list)
    confidence_scores: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_confidence_scores(self):
        if any(not 0 <= score <= 1 for score in self.confidence_scores.values()):
            raise ValueError("confidence scores must be between 0 and 1.")
        return self


class CompanyAndSanctionsProfile(StrictModel):
    business_model_summary: str
    capacity_utilization_summary: str
    top_10_customers_pct: float = Field(default=0.0, ge=0, le=100)
    top_10_suppliers_pct: float = Field(default=0.0, ge=0, le=100)
    has_long_term_contracts: bool = False
    single_supplier_dependency_pct: float = Field(default=0.0, ge=0, le=100)
    single_state_revenue_pct: float = Field(default=0.0, ge=0, le=100)
    export_revenue_pct: float = Field(default=0.0, ge=0, le=100)
    import_raw_material_pct: float = Field(default=0.0, ge=0, le=100)
    has_forex_hedging: bool = False
    macro_tailwinds: list[str] = Field(default_factory=list)
    sanctions_and_tariff_risks: list[str] = Field(default_factory=list)
    regulatory_and_governance_flags: list[str] = Field(default_factory=list)
    has_competing_promoter_entity: bool = False
    has_sebi_or_severe_compliance_flag: bool = False


class BookMethodsResult(StrictModel):
    total_issue_size_cr: float
    fresh_issue_cr: float
    ofs_cr: float
    fresh_issue_pct: float
    ofs_pct: float
    post_issue_shares: int
    post_issue_market_cap_cr: float
    pre_ipo_net_worth_cr: float
    post_ipo_net_worth_cr: float
    pre_ipo_debt_cr: float
    post_ipo_debt_cr: float
    pre_ipo_de_ratio: float
    post_ipo_de_ratio: float
    annual_interest_savings_cr: float
    capex_stress_test_status: Literal["PASS", "WARN", "FAIL", "NOT_APPLICABLE"]
    capex_stress_test_note: str
    cumulative_3yr_pat_cr: float
    cumulative_3yr_cfo_cr: float
    cfo_to_pat_3yr_pct: float
    cash_conversion_status: Literal["PASS", "FLAG"]
    latest_fy_pat_cr: float
    normalized_fy_pat_cr: float
    stub_annualized_pat_cr: float | None = None
    seasonality_warning: str | None = None
    post_issue_diluted_eps: float
    headline_post_issue_pe: float
    normalized_post_issue_pe: float
    post_issue_pb: float
    peer_avg_pe: float | None = None
    implied_pe_discount_pct: float | None = None


class SebiGuardrailItem(StrictModel):
    rule_id: str
    title: str
    sebi_provision: str
    status: Literal["PASS", "WARN", "FAIL", "INFO"]
    plain_english_explanation: str


class DualLensVerdict(StrictModel):
    short_term_verdict: Literal[
        "STRONG APPLY (High-Conviction Listing Pop)",
        "SELECTIVE APPLY",
        "SKIP",
    ]
    long_term_verdict: Literal["INVEST", "WATCHLIST (Post-Execution)", "AVOID"]
    empowering_headline: str
    short_term_rationale: str
    long_term_rationale: str
    top_3_catalysts: list[str] = Field(min_length=3, max_length=3)
    top_3_risks: list[str] = Field(min_length=3, max_length=3)
    pre_open_triggers: list[str] = Field(min_length=2)
    risk_ownership_note: str = (
        "You are in the driver's seat—this analysis equips you with financial "
        "information and disclosed risks, but equity markets carry inherent risk, "
        "and the final investment decision and risk rest solely with you."
    )


class AuditTrace(StrictModel):
    rubric_version: str = "v2.1"
    blind_mode_enforced: bool = True
    run_timestamp_utc: str
    formula_derivations: dict[str, str]
    page_citations: dict[str, int]
    extraction_confidence: dict[str, float]


class FullIPOAnalysisReport(StrictModel):
    extracted: ExtractedRHPData
    company_scan: CompanyAndSanctionsProfile
    book_methods: BookMethodsResult
    sebi_guardrails: list[SebiGuardrailItem]
    verdict: DualLensVerdict
    audit_trace: AuditTrace
