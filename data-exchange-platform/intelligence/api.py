"""FastAPI router for the intelligence collection subsystem."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from .service import get_intelligence_service


router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])


class LeadCreate(BaseModel):
    title: str
    catalog_item_id: str | None = None
    buyer: str = ""
    provider: str = ""
    source_url: str = ""
    source_id: str | None = None
    status: str = "new"
    priority: str = "medium"
    owner: str = ""
    contact_name: str = ""
    contact_phone: str = ""
    contact_email: str = ""
    budget_amount: float | None = None
    budget_currency: str = "CNY"
    deadline: str | None = None
    region: str = ""
    next_action: str = ""
    next_action_at: str | None = None
    notes: str = ""
    tags: list[str] = Field(default_factory=list)


class LeadUpdate(BaseModel):
    title: str | None = None
    buyer: str | None = None
    provider: str | None = None
    source_url: str | None = None
    status: str | None = None
    priority: str | None = None
    owner: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    budget_amount: float | None = None
    budget_currency: str | None = None
    deadline: str | None = None
    region: str | None = None
    next_action: str | None = None
    next_action_at: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    actor: str = ""


class ActivityCreate(BaseModel):
    activity_type: str = "note"
    content: str
    actor: str = ""
    next_action_at: str | None = None


class PriceObservationCreate(BaseModel):
    observation_type: str = "inquiry_quote"
    counterparty: str = ""
    price_amount: float = Field(gt=0)
    currency: str = "CNY"
    quantity: float = Field(gt=0)
    unit: str
    quote_date: str | None = None
    valid_until: str | None = None
    tax_included: bool | None = None
    annotation_included: bool | None = None
    license_scope: str = ""
    evidence_url: str = ""
    notes: str = ""
    verification_status: str = "partially_verified"
    actor: str = ""


class ExchangeDatasetSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    high_quality: bool | None = None
    refresh: bool = True
    force_refresh: bool = False
    max_pages: int = Field(default=3, ge=1, le=5)
    limit: int = Field(default=20, ge=1, le=50)
    cache_hours: int = Field(default=6, ge=1, le=72)


class OpportunitySearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    dimension: str = Field(default="overall", pattern="^(overall|buyer|urgent|budget|medical_fit|data_trade|evidence|freshness)$")
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=100)
    use_ai: bool = True
    include_raw: bool = False


@router.get("/overview")
def overview():
    return get_intelligence_service().overview()


@router.get("/sources")
def sources(kind: str | None = None, enabled: bool | None = None):
    return get_intelligence_service().list_sources(kind=kind, enabled=enabled)


@router.put("/sources/{source_id}/enabled")
def set_source_enabled(source_id: str, enabled: bool):
    try:
        return get_intelligence_service().set_source_enabled(source_id, enabled)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/crawl/{source_id}")
def crawl_source(source_id: str, full: bool = False):
    try:
        return get_intelligence_service().run_source(source_id, full=full)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/crawl")
def crawl_all(kind: str | None = Query(default=None, pattern="^(dataset|news|procurement|monitor)$")):
    return {"results": get_intelligence_service().run_all(kind=kind)}


@router.post("/freshness/check")
def check_freshness():
    return {"sources": get_intelligence_service().check_freshness()}


@router.get("/runs")
def runs(source_id: str | None = None, limit: int = Query(default=100, ge=1, le=500)):
    return get_intelligence_service().list_runs(source_id=source_id, limit=limit)


@router.get("/snapshots")
def snapshots(source_id: str | None = None, limit: int = Query(default=100, ge=1, le=500)):
    return get_intelligence_service().list_snapshots(source_id=source_id, limit=limit)


@router.get("/checkpoints")
def checkpoints():
    return get_intelligence_service().list_checkpoints()

@router.get("/source-coverage")
def source_coverage():
    return get_intelligence_service().source_coverage_audit()


@router.get("/services")
def services():
    return get_intelligence_service().service_status()


@router.get("/alerts")
def alerts(status: str | None = "open", limit: int = Query(default=100, ge=1, le=500)):
    return get_intelligence_service().list_alerts(status=status, limit=limit)


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: str):
    if not get_intelligence_service().acknowledge_alert(alert_id):
        raise HTTPException(status_code=404, detail="open alert not found")
    return {"status": "acknowledged", "alert_id": alert_id}


@router.get("/catalog")
def catalog(
    keyword: str | None = None,
    source_id: str | None = None,
    scope: str | None = Query(default=None, pattern="^(china|global)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    include_unusable: bool = Query(default=False),
):
    return get_intelligence_service().query_catalog(
        keyword=keyword,
        source_id=source_id,
        scope=scope,
        page=page,
        page_size=page_size,
        include_unusable=include_unusable,
    )


@router.post("/exchange-search")
def exchange_search(payload: ExchangeDatasetSearchRequest):
    try:
        return get_intelligence_service().search_exchange_datasets(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/exchange-search/runs")
def exchange_search_runs(limit: int = Query(default=50, ge=1, le=200)):
    return get_intelligence_service().list_exchange_search_runs(limit=limit)


@router.get("/news")
def news(
    keyword: str | None = None,
    source_id: str | None = None,
    topic: str | None = None,
    scope: str | None = Query(default=None, pattern="^(china|global)$"),
    hours: int | None = Query(default=None, ge=1, le=8760),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
):
    return get_intelligence_service().query_news(
        keyword=keyword, source_id=source_id, topic=topic, scope=scope,
        hours=hours, page=page, page_size=page_size,
    )


@router.get("/news-feed")
def news_feed(
    keyword: str | None = None,
    theme: str | None = None,
    scope: str | None = Query(default=None, pattern="^(china|global)$"),
    hours: int = Query(default=168, ge=1, le=720),
    limit: int = Query(default=24, ge=1, le=50),
    ai: bool = True,
):
    return get_intelligence_service().news_feed(
        keyword=keyword, theme=theme, scope=scope, hours=hours, limit=limit, ai=ai,
    )


@router.get("/briefing")
def briefing(hours: int = Query(default=72, ge=1, le=720)):
    return get_intelligence_service().briefing(hours=hours)


@router.post("/opportunities/refresh")
def refresh_opportunities():
    return get_intelligence_service().refresh_opportunities()


@router.get("/opportunities")
def opportunities(
    opportunity_type: str | None = Query(default=None),
    min_score: float = Query(default=0, ge=0, le=100),
    dimension: str = Query(default="overall", pattern="^(overall|buyer|urgent|budget|medical_fit|data_trade|evidence|freshness)$"),
    keyword: str | None = Query(default=None, max_length=200),
    include_raw: bool = Query(default=False),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
):
    service = get_intelligence_service()
    if keyword:
        return service.search_opportunities(
            query=keyword,
            dimension=dimension,
            offset=offset,
            limit=limit,
            use_ai=False,
            include_raw=include_raw,
        )
    return service.query_opportunities(
        opportunity_type=opportunity_type,
        min_score=min_score,
        dimension=dimension,
        offset=offset,
        limit=limit,
        include_raw=include_raw,
    )


@router.post("/opportunities/search")
def search_opportunities(payload: OpportunitySearchRequest):
    return get_intelligence_service().search_opportunities(**payload.model_dump())


@router.get("/leads")
def leads(status: str | None = None, owner: str | None = None, keyword: str | None = None):
    return get_intelligence_service().list_leads(status=status, owner=owner, keyword=keyword)


@router.post("/leads")
def create_lead(payload: LeadCreate):
    try:
        return get_intelligence_service().create_lead(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/leads/from-opportunity/{opportunity_id}")
def create_lead_from_opportunity(opportunity_id: str, owner: str = ""):
    try:
        return get_intelligence_service().create_lead_from_opportunity(opportunity_id, owner=owner)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/leads/from-catalog/{catalog_item_id}")
def create_lead_from_catalog(catalog_item_id: str, owner: str = ""):
    try:
        return get_intelligence_service().create_lead_from_catalog(
            catalog_item_id, owner=owner,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/leads/{lead_id}")
def update_lead(lead_id: str, payload: LeadUpdate):
    data = payload.model_dump(exclude_unset=True)
    actor = data.pop("actor", "")
    try:
        return get_intelligence_service().update_lead(lead_id, data, actor=actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/leads/{lead_id}/activities")
def lead_activities(lead_id: str):
    return get_intelligence_service().list_lead_activities(lead_id)


@router.post("/leads/{lead_id}/activities")
def add_lead_activity(lead_id: str, payload: ActivityCreate):
    try:
        return get_intelligence_service().add_lead_activity(lead_id, **payload.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/price-observations")
def price_observations(
    lead_id: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
):
    return get_intelligence_service().list_price_observations(
        lead_id=lead_id, limit=limit,
    )


@router.post("/leads/{lead_id}/price-observations")
def add_price_observation(lead_id: str, payload: PriceObservationCreate):
    try:
        return get_intelligence_service().add_price_observation(
            lead_id, payload.model_dump(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/provider-contacts")
def provider_contacts(active: bool | None = True):
    return get_intelligence_service().list_provider_contacts(active=active)


@router.post("/contacts/check")
def check_contacts():
    return get_intelligence_service().check_contact_health()


@router.get("/contacts/health")
def contact_health(limit: int = Query(default=300, ge=1, le=1000)):
    return get_intelligence_service().list_contact_health(limit=limit)


@router.get("/leads-export.csv")
def export_leads():
    rows = get_intelligence_service().list_leads()["data"]
    output = io.StringIO()
    fields = ["lead_id", "title", "buyer", "status", "priority", "owner", "budget_amount", "budget_currency",
              "deadline", "region", "contact_name", "contact_phone", "contact_email", "next_action", "next_action_at",
              "notes", "source_url", "created_at", "updated_at"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader(); writer.writerows(rows)
    return Response(content="\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=medical-business-leads.csv"})
