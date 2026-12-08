"""CreditLens local API. Raw income is annual USD or explicitly tagged INR lakh."""
from typing import Any, Literal
import os
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

import predict as backend
from income_conversion import HOUSEHOLD_PPP, model_units
import decision_tools

app = FastAPI(title="CreditLens API", version="1.0.0")
ORIGINS = tuple(dict.fromkeys(("http://127.0.0.1:5173", "http://localhost:5173") +
    tuple(origin.strip().rstrip('/') for origin in os.getenv('CREDITLENS_ORIGINS', '').split(',') if origin.strip())))
app.add_middleware(CORSMiddleware, allow_origins=list(ORIGINS),
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
                   allow_credentials=False)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    # CORS alone hides responses; also reject browser requests from other origins.
    origin = request.headers.get("origin")
    # Proxy HTTPS termination preserves the public Host. Match the origin host
    # to that host rather than trusting arbitrary forwarded headers.
    parsed = urlsplit(origin) if origin else None
    same_origin = parsed is not None and parsed.scheme in ('http', 'https') and parsed.netloc == request.headers.get('host') and not parsed.path and not parsed.query and not parsed.fragment
    if origin and origin not in ORIGINS and not same_origin:
        return JSONResponse({"message": "This API accepts only the configured CreditLens frontend."},
                            status_code=403, headers={"Cache-Control": "no-store"})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class ApplicationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    # Keep raw value types; existing validation must reject strings and booleans.
    applicant: dict[str, Any]
    income_mode: Literal['usd', 'inr_lakh'] = 'usd'


class ScenarioRequest(ApplicationRequest):
    changes: dict[str, Any]
    changes_income_mode: Literal['usd', 'inr_lakh'] | None = None


class IncomeSearchRequest(ApplicationRequest):
    lower: float
    upper: float
    step: float
    direction: Literal['higher', 'lower', 'either'] = 'either'


@app.exception_handler(RequestValidationError)
async def request_error(request: Request, error: RequestValidationError):
    # Do not echo or log the submitted body (including malformed JSON).
    return JSONResponse({"message": "Invalid request. Supply an applicant object and, for "
                         "a comparison, a changes object. Use numbers or null for numerical fields."},
                        status_code=422)


def run_model(operation):
    try:
        return JSONResponse(operation())
    except (ValueError, TypeError, OverflowError) as error:
        return JSONResponse({"message": str(error)}, status_code=422)
    except Exception:
        # No request-body or exception-value logging; keep internal errors private.
        return JSONResponse({"message": "The saved model could not complete this request. "
                             "Please try again later."}, status_code=500)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/analyse")
def analyse(request: ApplicationRequest):
    def calculate():
        applicant = model_units(request.applicant, request.income_mode)
        return {"prediction": backend.predict_application(applicant),
                "explanation": backend.explain_application(applicant)}
    return run_model(calculate)


@app.post("/api/what-if")
def what_if(request: ScenarioRequest):
    return run_model(lambda: backend.what_if_application(
        model_units(request.applicant, request.income_mode),
        model_units(request.changes, request.changes_income_mode or request.income_mode)))


@app.get("/api/model")
def model_information():
    # All model identity, threshold and evaluation facts come from the loaded artifact.
    metadata = backend._ARTIFACT["metadata"]
    return {
        "name": metadata["model_name"], "threshold": float(backend._ARTIFACT["threshold"]),
        "evaluation": metadata["evaluation"],
        "dataset": metadata["dataset"],
        "confusion_matrix": metadata["confusion_matrix"],
        "feature_columns": metadata["feature_columns"],
        "class_labels": metadata["class_labels"],
        "validation_comparison": metadata["validation_comparison"],
        "example": {"reports": 2, "age": 30.75, "income": 23150, "owner": "no",
                    "selfemp": "no", "dependents": 1, "months": 17, "majorcards": 1, "active": 8},
        "example_source": "Existing training applicant at CSV index 647",
        "income_units": "API income_mode: usd (annual USD, default) or inr_lakh (annual INR lakh). ML function inputs and explanation raw values: USD 10,000 units.",
        "income_ppp": HOUSEHOLD_PPP,
        "exploration": decision_tools.exploration_settings(),
        "evaluation_source": "Loaded model artifact: original-only held-out test evaluation; see credit_card_approval.ipynb",
        "limitations": [
            "Historical recorded decisions do not establish fairness or appropriate lending decisions.",
            "The original test applications were evaluated in earlier project work; they were excluded from this run's model and threshold selection.",
            "Synthetic rows were excluded from this run because their original application links could not be verified.",
            "Dependents sources disagree about an offset of one. Preserve the recorded value without adjustment.",
            "Major cards retains the observed 0/1 encoding. Whether 1 means exactly one or at least one is unresolved.",
            "Income is annual USD; gross/net, household/individual and inflation-adjustment bases are unspecified.",
            "Missing numerical values use saved training medians; ages below 1 are treated as missing.",
            "Expenditure and share were excluded because of potential outcome leakage.",
            "Unusual scenarios may be outside representative training inputs. Predictions are model associations, not causal effects or guaranteed approval."
        ]
    }


@app.post('/api/income-search')
def search_income(request: IncomeSearchRequest):
    return run_model(lambda: decision_tools.income_search(
        request.applicant, request.income_mode, request.lower, request.upper, request.step, request.direction))


@app.post('/api/compare-models')
def compare_models(request: ApplicationRequest):
    return run_model(lambda: decision_tools.compare_models(request.applicant, request.income_mode))


# Register the website after API routes so /api keeps its existing behavior.
DIST = Path(__file__).resolve().parent / 'frontend' / 'dist'
if (DIST / 'index.html').is_file():
    app.mount('/', StaticFiles(directory=DIST, html=True), name='frontend')
