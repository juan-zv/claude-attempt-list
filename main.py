"""
walmart.py — Core search + cart-link builder.

Async-first, logging-based, no CLI side-effects.
Designed to be imported by the FastAPI layer (api.py).
"""

import asyncio
import json
import logging
import re
import urllib.parse
from dataclasses import asdict, dataclass, field

from curl_cffi.requests import AsyncSession
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.walmart.com/",
}

SEARCH_URL = "https://www.walmart.com/search?q={query}"
CART_URL = "https://affil.walmart.com/cart/addToCart?items={items}"

REQUEST_TIMEOUT = 12.0  # seconds
RATE_LIMIT_DELAY = 1.0  # seconds between requests — avoids Walmart rate-limiting


# ── Data models ───────────────────────────────────────────────────────────────


@dataclass
class FoundItem:
    searched_item: str
    id: str
    name: str
    price: str
    url: str


@dataclass
class CartResult:
    cart_url: str
    items_found: int
    total_requested: int
    estimated_total: float
    found: list[FoundItem] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "cart_url": self.cart_url,
            "items_found": self.items_found,
            "total_requested": self.total_requested,
            "estimated_total": self.estimated_total,
            "found": [asdict(item) for item in self.found],
            "not_found": self.not_found,
        }


# ── Internal helpers ──────────────────────────────────────────────────────────


def _extract_price(item: dict) -> str:
    """Pull a human-readable price string from a Walmart search-result dict."""
    try:
        price = item["priceInfo"]["currentPrice"]["price"]
        unit = item["priceInfo"]["currentPrice"].get("currencyUnit", "$")
        if price:
            return f"{unit}{float(price):.2f}"
    except (KeyError, TypeError):
        pass

    try:
        line = item["priceInfo"]["linePrice"]
        if line:
            return str(line)
    except (KeyError, TypeError):
        pass

    try:
        price = item["price"]
        if price:
            return f"${float(price):.2f}"
    except (KeyError, TypeError):
        pass

    return "price unknown"


def _extract_items_from_next_data(html: str) -> list[dict]:
    """Parse Walmart's __NEXT_DATA__ JSON blob and return the item list."""
    soup = BeautifulSoup(html, "html.parser")
    script_tag = soup.find("script", {"id": "__NEXT_DATA__"})
    if not script_tag or not script_tag.string:
        return []

    try:
        data = json.loads(script_tag.string)
    except json.JSONDecodeError:
        return []

    try:
        stacks = (
            data["props"]["pageProps"]["initialData"]["searchResult"]["itemStacks"]
        )
        for stack in stacks:
            items = stack.get("items", [])
            if items:
                return items
    except (KeyError, TypeError, IndexError):
        pass

    return []


def _fallback_regex_item_id(html: str) -> str | None:
    """Last-resort regex scrape for a numeric item id."""
    m = re.search(r'"usItemId"\s*:\s*"(\d+)"', html)
    if m:
        return m.group(1)
    m = re.search(r'/ip/[^/"]+/(\d+)', html)
    if m:
        return m.group(1)
    return None


# ── Public async API ──────────────────────────────────────────────────────────


async def search_item(
    session: AsyncSession, item_name: str
) -> FoundItem | None:
    """
    Search Walmart for *item_name* using curl_cffi to impersonate
    Chrome's TLS fingerprint (bypasses PerimeterX bot detection).
    Returns a FoundItem on success, or None.
    """
    query = urllib.parse.quote_plus(item_name)
    url = SEARCH_URL.format(query=query)

    try:
        resp = await session.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )
        resp.raise_for_status()
    except Exception as exc:
        logger.warning("Network error searching '%s': %s", item_name, exc)
        return None

    html = resp.text
    logger.info(
        "Response for '%s': status=%s, length=%d, has __NEXT_DATA__=%s, has usItemId=%s, title=%s",
        item_name,
        resp.status_code,
        len(html),
        '"__NEXT_DATA__"' if '__NEXT_DATA__' in html else 'NO',
        'YES' if 'usItemId' in html else 'NO',
        (html.split("<title>")[1].split("</title>")[0][:80]) if "<title>" in html else "no-title",
    )
    results = _extract_items_from_next_data(html)

    for result in results:
        item_id = str(result.get("usItemId") or result.get("id") or "").strip()
        if not item_id or not item_id.isdigit():
            continue

        name = result.get("name") or result.get("displayName") or item_name
        price = _extract_price(result)
        link = f"https://www.walmart.com/ip/{item_id}"
        return FoundItem(
            searched_item=item_name, id=item_id, name=name, price=price, url=link
        )

    fallback_id = _fallback_regex_item_id(html)
    if fallback_id:
        return FoundItem(
            searched_item=item_name,
            id=fallback_id,
            name=item_name,
            price="price unknown",
            url=f"https://www.walmart.com/ip/{fallback_id}",
        )

    return None


async def build_cart(items: list[str]) -> CartResult:
    """
    Search Walmart for every string in *items* and return a CartResult
    containing the aggregated add-to-cart URL and per-item details.
    """
    found: list[FoundItem] = []
    not_found: list[str] = []

    async with AsyncSession(impersonate="chrome") as session:
        for item_name in items:
            result = await search_item(session, item_name)
            if result:
                logger.info(
                    "Found: %-28s → %s  %s",
                    item_name,
                    result.name[:40],
                    result.price,
                )
                found.append(result)
            else:
                logger.info("Not found: %s", item_name)
                not_found.append(item_name)
            # Sequential delay to avoid rate-limiting
            await asyncio.sleep(RATE_LIMIT_DELAY)

    if not found:
        return CartResult(
            cart_url="",
            items_found=0,
            total_requested=len(items),
            estimated_total=0.0,
            found=[],
            not_found=not_found,
        )

    # Estimate subtotal (best-effort)
    total = 0.0
    for f in found:
        m = re.search(r"[\d.]+", f.price)
        if m:
            total += float(m.group())

    ids = ",".join(f.id for f in found)
    cart_url = CART_URL.format(items=ids)

    return CartResult(
        cart_url=cart_url,
        items_found=len(found),
        total_requested=len(items),
        estimated_total=round(total, 2),
        found=found,
        not_found=not_found,
    )
