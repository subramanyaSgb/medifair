import os
import tomllib
from pathlib import Path

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.bill_review import router as bill_review_router
from app.extraction import router as extraction_router
from app.extraction import uploads_disabled
from app.framework import create_app
from app.hospital_review import router as hospital_review_router
from app.samples import DEMO_SOURCE, SAMPLES, ReviewBill, build_letter, evaluate

ROOT = Path(__file__).resolve().parent
app = create_app(title="MediFair")
app.include_router(extraction_router)
app.include_router(bill_review_router)
app.include_router(hospital_review_router)
PUBLIC = ROOT.parent / "public"
app.mount("/assets", StaticFiles(directory=PUBLIC / "assets", check_dir=False), name="assets")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")


def error(code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@app.middleware("http")
async def privacy_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; "
        "frame-ancestors 'none'; base-uri 'none'"
    )
    if request.url.path == "/assets/pdfjs-6.5.438/pdf.worker.min.mjs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; connect-src 'none'"
        )
    if request.url.path.startswith("/api/") or request.url.path == "/healthz":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error("invalid_input", "Check the bill date, quantities and amounts.", 422)


@app.get("/")
def prototype_home():
    return FileResponse(PUBLIC / "index.html")


@app.get("/manifest.webmanifest")
def web_manifest():
    return FileResponse(PUBLIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(
        PUBLIC / "sw.js", media_type="application/javascript", headers={"Cache-Control": "no-cache"}
    )


@app.get("/classic")
def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})


@app.get("/healthz")
def health():
    disabled = uploads_disabled()
    return {
        "status": "ok",
        "version": tomllib.loads((ROOT.parent / "pyproject.toml").read_text())["project"]["version"],
        "commit": os.environ.get("VERCEL_GIT_COMMIT_SHA", ""),
        "mode": "ocr_and_sample_demo",
        "uploads_enabled": not disabled and bool(
            os.environ.get("GROQ_API_KEY") or os.environ.get("OCR_SPACE_API_KEY")
        ),
        "uploads_disabled": disabled,
        "ocr_backup_enabled": bool(os.environ.get("OCR_SPACE_API_KEY")),
        "price_references_verified": False,
    }


@app.get("/api/v1/samples")
def samples():
    return [
        {"id": sample_id, "title": sample["title"], "summary": sample["summary"]}
        for sample_id, sample in SAMPLES.items()
    ]


@app.get("/api/v1/samples/{sample_id}")
def get_sample(sample_id: str):
    return SAMPLES.get(sample_id) or error("sample_missing", "Choose an available sample.", 404)


@app.get("/api/v1/sources")
def sources():
    return [DEMO_SOURCE]


@app.post("/api/v1/analyses/{sample_id}")
def analyze(sample_id: str, bill: ReviewBill):
    if sample_id not in SAMPLES:
        return error("sample_missing", "Choose an available sample.", 404)
    if not all(line.confirmed for line in bill.lines):
        return error("unconfirmed_lines", "Confirm every bill line before continuing.", 422)
    return evaluate(sample_id, bill)


@app.post("/api/v1/letters/{sample_id}")
def letter(sample_id: str, bill: ReviewBill):
    report = analyze(sample_id, bill)
    if isinstance(report, JSONResponse):
        return report
    return {"letter": build_letter(bill, report["findings"])}
