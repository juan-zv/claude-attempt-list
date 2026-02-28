"""
api.py — FastAPI application for the Walmart Cart Generator.

Run with:
    uvicorn api:app --host 0.0.0.0 --port 8000
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from main import build_cart

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown hooks) ───────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Walmart Cart API is starting up")
    yield
    logger.info("Walmart Cart API is shutting down")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Walmart Cart API",
    description="Receives a list of grocery items and returns a Walmart add-to-cart link.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Schemas ───────────────────────────────────────────────────────────────────


class GroceryListRequest(BaseModel):
    items: list[str] = Field(
        ..., min_length=1, max_length=50,
        examples=[["whole milk gallon", "sourdough bread", "cheddar cheese"]],
        description="List of grocery item search strings (1–50 items).",
    )


class FoundItemResponse(BaseModel):
    searched_item: str
    id: str
    name: str
    price: str
    url: str


class CartResponse(BaseModel):
    cart_url: str
    items_found: int
    total_requested: int
    estimated_total: float
    found: list[FoundItemResponse]
    not_found: list[str]


# ── Endpoints ─────────────────────────────────────────────────────────────────


@app.get("/")
async def root():
    """Redirect browsers hitting the root URL to the interactive docs."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")


@app.get("/health")
async def health_check():
    """Simple liveness probe for load balancers / container orchestrators."""
    return {"status": "ok"}


@app.post("/generate-cart", response_model=CartResponse)
async def generate_cart(request: GroceryListRequest):
    """
    Accept a JSON body with an `items` array of grocery search strings.
    Returns the Walmart add-to-cart URL and per-item details.
    """
    logger.info("Received request with %d item(s)", len(request.items))

    try:
        result = await build_cart(request.items)
    except Exception:
        logger.exception("Unexpected error while building cart")
        raise HTTPException(status_code=500, detail="Internal server error")

    if not result.cart_url:
        raise HTTPException(
            status_code=404,
            detail="No items could be found on Walmart for the given list.",
        )

    return result.to_dict()
