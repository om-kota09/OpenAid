import logging
import uuid
from datetime import datetime

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import ratelimit
from . import search as search_service
from .admin import Conflict, NotFound
from .admin import router as admin_router
from .assistant.providers import AnswerProvider, ExtractiveProvider, OpenAICompatibleProvider
from .assistant.service import AskContext, ask
from .auth import AuthError
from .config import get_settings
from .db import get_engine, get_session
from .documents.api import DocumentError
from .documents.api import router as documents_router
from .geo import (
    CITY_COUNTIES,
    COUNTY_NAMES,
    LAUNCH_COUNTIES,
    UnknownArea,
    ZipNotSupported,
    resolve_area,
    split_zip,
)
from .models import CorrectionReport, Service, ServiceSource
from .plans import PlanError
from .plans import router as plans_router
from .schemas import (
    AreaInfo,
    AskRequest,
    AskResponse,
    AuthInfo,
    Capabilities,
    CorrectionIn,
    CorrectionOut,
    ErrorBody,
    Health,
    Location,
    MapPoint,
    Relaxation,
    ResourceDetail,
    ResultCard,
    SearchRequest,
    SearchResponse,
    SourceCitation,
)
from .texting import router as texting_router

log = logging.getLogger("openaid.api")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict | None = None):
        self.status, self.code, self.message, self.details = status, code, message, details


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="OpenAid API",
        version="0.1.0",
        responses={422: {"model": ErrorBody}, 404: {"model": ErrorBody}},
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = response.headers.get("Cache-Control", "no-store")
        return response

    def _error(request: Request, status: int, code: str, message: str, details: dict | None = None):
        rid = getattr(request.state, "request_id", "unknown")
        body = ErrorBody(code=code, message=message, request_id=rid, details=details)
        return JSONResponse(status_code=status, content=body.model_dump())

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):  # type: ignore[no-untyped-def]
        return _error(request, exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(AuthError)
    async def _auth(request: Request, exc: AuthError):  # type: ignore[no-untyped-def]
        response = _error(request, exc.status, exc.code, exc.message)
        if exc.status == 401:
            response.headers["WWW-Authenticate"] = "Bearer"
        return response

    @app.exception_handler(Conflict)
    async def _conflict(request: Request, exc: Conflict):  # type: ignore[no-untyped-def]
        return _error(
            request,
            409,
            "version_conflict",
            "Someone else changed this record. Reload it and apply your edit again.",
            {"current_version": exc.current_version},
        )

    @app.exception_handler(DocumentError)
    async def _document(request: Request, exc: DocumentError):  # type: ignore[no-untyped-def]
        return _error(request, exc.status, exc.code, exc.message)

    @app.exception_handler(PlanError)
    async def _plan_error(request: Request, exc: PlanError):  # type: ignore[no-untyped-def]
        return _error(request, exc.status, exc.code, exc.message)

    @app.exception_handler(NotFound)
    async def _not_found(request: Request, exc: NotFound):  # type: ignore[no-untyped-def]
        return _error(request, 404, "not_found", "Not found.")

    @app.exception_handler(ratelimit.RateLimited)
    async def _limited(request: Request, exc: ratelimit.RateLimited):  # type: ignore[no-untyped-def]
        response = _error(
            request, 429, "rate_limited", "Too many requests. Please wait and try again."
        )
        response.headers["Retry-After"] = str(exc.retry_after)
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):  # type: ignore[no-untyped-def]
        # Do not echo input values back: search text may be sensitive.
        fields = [{"loc": list(e["loc"]), "type": e["type"]} for e in exc.errors()]
        return _error(request, 422, "validation_error", "Request is invalid.", {"fields": fields})

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):  # type: ignore[no-untyped-def]
        return _error(request, exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):  # type: ignore[no-untyped-def]
        log.exception("unhandled error request_id=%s", getattr(request.state, "request_id", "?"))
        return _error(request, 500, "internal_error", "Something went wrong on our side.")

    @app.get("/health/live", response_model=Health, tags=["health"])
    def live() -> Health:
        return Health(status="ok", database="ok")

    @app.get("/health/ready", response_model=Health, tags=["health"])
    def ready(session: Session = Depends(get_session)) -> JSONResponse:
        try:
            session.execute(text("SELECT 1"))
        except Exception:
            body = Health(status="unavailable", database="unavailable")
            return JSONResponse(status_code=503, content=body.model_dump())
        return JSONResponse(content=Health(status="ok", database="ok").model_dump())

    @app.get("/v1/capabilities", response_model=Capabilities, tags=["meta"])
    def capabilities() -> Capabilities:
        # Capability status comes from backend configuration, not a UI build flag.
        return Capabilities(
            mode=settings.mode.value,
            directory=True,
            accounts=settings.auth_configured,
            assistant=get_answer_provider() is not None,
            # Named on the Ask page: questions are sent to this outside service.
            assistant_external=settings.assistant_provider_label
            if settings.assistant_provider == "openai_compatible"
            else None,
            documents=settings.documents_enabled,
            datasets=settings.visible_datasets,
            auth=AuthInfo(url=settings.browser_auth_url, public_key=settings.auth_public_key)
            if settings.browser_auth_url
            else None,
        )

    @app.get("/v1/areas", tags=["resources"])
    def areas() -> dict:
        return {
            "launch_counties": [{"code": c, "name": COUNTY_NAMES[c]} for c in LAUNCH_COUNTIES],
            "cities": sorted(CITY_COUNTIES),
        }

    @app.post("/v1/resources/search", response_model=SearchResponse, tags=["resources"])
    def search(
        req: SearchRequest, request: Request, session: Session = Depends(get_session)
    ) -> SearchResponse:
        ratelimit.check(session, request, "search")
        # A ZIP code typed among the words ("food 60608") never matches listing text; use it
        # as the area when none is chosen, and drop it from the words either way (D-042).
        from_query = False
        if req.q:
            zip_code, words = split_zip(req.q)
            if zip_code:
                from_query = not req.area
                req = req.model_copy(update={"q": words or None, "area": req.area or zip_code})
        area = None
        if req.area:
            try:
                area = resolve_area(req.area)
            except ZipNotSupported:
                raise ApiError(
                    422,
                    "zip_not_supported",
                    "We don't recognize that ZIP code in Illinois. Choose your county instead.",
                    {"counties": list(LAUNCH_COUNTIES)},
                ) from None
            except UnknownArea:
                raise ApiError(
                    422,
                    "unknown_area",
                    "We don't recognize that place. Choose your county instead.",
                    {"counties": list(LAUNCH_COUNTIES)},
                ) from None
        plan = search_service.SearchPlan(req=req, area=area, datasets=settings.visible_datasets)
        total, services = search_service.search(session, plan)
        corrected = None
        if total == 0 and req.q:
            fixed = search_service.corrected_query(session, plan)
            if fixed:
                retry = search_service.SearchPlan(
                    req=req.model_copy(update={"q": fixed}),
                    area=area,
                    datasets=settings.visible_datasets,
                )
                fixed_total, fixed_services = search_service.search(session, retry)
                if fixed_total:
                    plan, total, services, corrected = retry, fixed_total, fixed_services, fixed
        partial = False
        # Few exact matches can hide better ones ("free legal advice" matching one page):
        # widen to partial matching, where records matching every word still rank first.
        if total < search_service.PARTIAL_BELOW and search_service.partial_possible(plan.req.q):
            loose = search_service.SearchPlan(
                req=plan.req, area=area, datasets=settings.visible_datasets, partial=True
            )
            loose_total, loose_services = search_service.search(session, loose)
            if loose_total:
                plan, total, services, partial = loose, loose_total, loose_services, True
        relax = search_service.relaxations(session, plan) if total == 0 else []
        return SearchResponse(
            total=total,
            page=req.page,
            page_size=req.page_size,
            items=[
                _card(s, search_service.reasons_for(s, plan), plan.distances.get(s.id))
                for s in services
            ],
            area=AreaInfo(
                query=area.query,
                counties=list(area.counties),
                ambiguous=area.ambiguous,
                in_launch_region=area.in_launch_region,
                kind=area.kind,  # type: ignore[arg-type]
                distances=area.point is not None,
                from_query=from_query,
            )
            if area
            else None,
            relaxations=[Relaxation(filter=f, count=n) for f, n in relax],  # type: ignore[arg-type]
            corrected_query=corrected,
            partial_match=partial,
            sort="nearest" if req.sort == "nearest" and area and area.point else "relevance",
        )

    def _public_service(session: Session, slug: str) -> Service:
        service = session.execute(
            select(Service)
            .where(
                Service.slug == slug,
                Service.publication_state == "published",
                Service.dataset.in_(settings.visible_datasets),
            )
            .options(
                selectinload(Service.organization),
                selectinload(Service.areas),
                selectinload(Service.languages),
                selectinload(Service.locations),
                selectinload(Service.sources).selectinload(ServiceSource.source),
            )
        ).scalar_one_or_none()
        if service is None:
            raise ApiError(404, "not_found", "This resource is not available.")
        return service

    @app.get("/v1/resources/{slug}", response_model=ResourceDetail, tags=["resources"])
    def detail(slug: str, session: Session = Depends(get_session)) -> ResourceDetail:
        s = _public_service(session, slug)
        card = _card(s, [])
        return ResourceDetail(
            **card.model_dump(),
            description=s.description,
            description_es=s.description_es,
            eligibility=s.eligibility,
            fee_details=s.fee_details,
            what_to_bring=s.what_to_bring,
            email=s.email,
            url=s.url,
            organization_website=s.organization.website,
            locations=[
                Location(
                    label=loc.label,
                    address=loc.address,
                    city=loc.city,
                    county_code=loc.county_code,
                    hours=loc.hours,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                )
                for loc in s.locations
            ],
            sources=[
                SourceCitation(
                    url=link.source.canonical_url,
                    publisher=link.source.publisher,
                    retrieved_at=link.source.retrieved_at,
                    excerpt=link.excerpt,
                    supports=link.supports,
                )
                for link in s.sources
            ],
            source_retrieved_at=s.source_retrieved_at,
            link_checked_at=s.link_checked_at,
            source_checked_at=s.source_checked_at,
            human_reviewed_at=s.human_reviewed_at,
            publication_state=s.publication_state,  # type: ignore[arg-type]
            version=s.version,
        )

    @app.post(
        "/v1/resources/{slug}/corrections",
        response_model=CorrectionOut,
        status_code=201,
        tags=["resources"],
    )
    def report_correction(
        slug: str, body: CorrectionIn, request: Request, session: Session = Depends(get_session)
    ) -> CorrectionOut:
        ratelimit.check(session, request, "correction")
        s = _public_service(session, slug)
        report = CorrectionReport(service_id=s.id, field=body.field, message=body.message)
        session.add(report)
        session.commit()
        return CorrectionOut(id=report.id, status=report.status)

    @app.post("/v1/assistant/ask", response_model=AskResponse, tags=["assistant"])
    def assistant_ask(
        body: AskRequest,
        request: Request,
        session: Session = Depends(get_session),
        provider: AnswerProvider | None = Depends(get_answer_provider),
    ) -> AskResponse:
        # The question is never logged or stored; only the rate-limit counter is written.
        ratelimit.check(session, request, "ask")
        ctx = AskContext(session, get_engine(), settings, provider, locale=body.locale)
        return ask(ctx, body)

    app.include_router(admin_router)
    if settings.dev_auth_enabled:  # development mode only, enforced in config (D-030)
        from .devauth import router as devauth_router

        app.include_router(devauth_router)
    app.include_router(documents_router)
    app.include_router(plans_router)
    app.include_router(texting_router)
    return app


def get_answer_provider() -> AnswerProvider | None:
    """Overridable dependency: the configured provider, or None when answers are off."""
    settings = get_settings()
    if settings.assistant_provider == "extractive":
        return ExtractiveProvider()
    if settings.assistant_provider == "openai_compatible" and settings.assistant_api_key:
        return OpenAICompatibleProvider(
            settings.assistant_api_base,
            str(settings.assistant_model),
            # A key pasted into Secret Manager often ends in a newline, which no HTTP header allows.
            settings.assistant_api_key.get_secret_value().strip(),
            settings.assistant_timeout_seconds,
            settings.assistant_provider_label,
            settings.assistant_reasoning_effort,
        )
    return None


def _checked_at(s: Service) -> datetime | None:
    return s.human_reviewed_at or s.source_checked_at


SUMMARY_CHARS = 180


def _summary(text: str | None) -> str | None:
    """The description cut to its first sentence, or to whole words, for a result card."""
    if not text:
        return None
    text = " ".join(text.split())
    end = text.find(". ")
    if 0 < end < SUMMARY_CHARS:
        return text[: end + 1]
    if len(text) <= SUMMARY_CHARS:
        return text
    cut = text[:SUMMARY_CHARS].rsplit(" ", 1)[0].rstrip(",;:")
    return f"{cut}…"


def _card(s: Service, reasons: list, distance: float | None = None) -> ResultCard:
    return ResultCard(
        id=s.id,
        slug=s.slug,
        name=s.name,
        organization=s.organization.name,
        summary=_summary(s.description),
        summary_es=_summary(s.description_es),
        phone=s.phone,
        categories=s.categories,  # type: ignore[arg-type]
        fee_status=s.fee_status,  # type: ignore[arg-type]
        languages=sorted(entry.language for entry in s.languages) or None,
        delivery_modes=list(s.delivery_modes) or None,  # type: ignore[arg-type]
        coverage=sorted(a.code for a in s.areas) or None,
        review_state=s.review_state,  # type: ignore[arg-type]
        checked_at=_checked_at(s),
        reasons=reasons,
        dataset=s.dataset,
        distance_miles=distance,
        points=[
            MapPoint(lat=loc.latitude, lon=loc.longitude, label=loc.label or loc.city)
            for loc in s.locations
            if loc.latitude is not None and loc.longitude is not None
        ],
    )


app = create_app()
