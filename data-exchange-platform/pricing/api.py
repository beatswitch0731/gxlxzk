"""FastAPI router for price evidence, benchmarks and deal review."""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .intelligence import get_price_intelligence_service


router = APIRouter(prefix="/api/price-intelligence", tags=["price-intelligence"])


class EvidenceCreate(BaseModel):
    title: str
    data_category: str = "medical_dataset"
    modality: str = ""
    specialty: str = ""
    annotation: str = ""
    license_scope: str = ""
    region: str = ""
    claim_type: str
    price_amount: float = Field(gt=0)
    currency: str = "CNY"
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = None
    unit_price: float | None = Field(default=None, gt=0)
    price_raw: str = ""
    quantity_raw: str = ""
    derivation_note: str = ""
    source_id: str | None = None
    source_name: str
    source_url: str
    source_authority: str
    published_at: str | None = None
    date_confidence: str = "declared"
    evidence_score: float = Field(default=60, ge=0, le=100)
    verification_status: str = "partially_verified"
    benchmark_eligible: bool = True
    exclusion_reason: str = ""
    is_public: bool = True
    canonical_deal_key: str | None = None
    metadata: dict = Field(default_factory=dict)


class BenchmarkRequest(BaseModel):
    unit: str
    modality: str = ""
    specialty: str = ""
    annotation: str = ""
    license_scope: str = ""
    region: str = ""
    quantity: float = Field(default=0, ge=0)


class QuoteReviewRequest(BenchmarkRequest):
    title: str = ""
    role: str = "seller"
    quote_unit_price: float = Field(gt=0)
    quantity: float = Field(gt=0)
    currency: str = "CNY"
    acquisition_unit_price: float | None = Field(default=None, gt=0)
    minimum_margin_percent: float = Field(default=20, ge=0, lt=100)


@router.get("/overview")
def overview():
    return get_price_intelligence_service().overview()


@router.post("/sync")
def sync_evidence():
    return get_price_intelligence_service().sync_known_evidence()


@router.get("/evidence")
def evidence(
    unit: str | None = None,
    eligible: bool | None = None,
    verification_status: str | None = None,
    query: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=1000),
):
    return get_price_intelligence_service().list_evidence(
        unit=unit,
        eligible=eligible,
        verification_status=verification_status,
        query=query,
        offset=offset,
        limit=limit,
    )


@router.get("/evidence/{evidence_id}")
def evidence_detail(evidence_id: str):
    try:
        return get_price_intelligence_service().get_evidence(evidence_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="price evidence not found") from exc


@router.get("/reviews")
def reviews(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
):
    return get_price_intelligence_service().list_reviews(offset=offset, limit=limit)


@router.get("/sources")
def evidence_sources(eligible: bool = True):
    return get_price_intelligence_service().list_evidence_sources(eligible=eligible)


@router.post("/evidence")
def create_evidence(payload: EvidenceCreate):
    try:
        return get_price_intelligence_service().add_evidence(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/benchmark")
def benchmark(payload: BenchmarkRequest):
    try:
        return get_price_intelligence_service().benchmark(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/review-quote")
def review_quote(payload: QuoteReviewRequest):
    try:
        return get_price_intelligence_service().review_quote(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
