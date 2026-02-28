"""
walmart_cart.py
---------------
Converts a list of grocery item strings into a Walmart.com add-to-cart link,
showing each matched product name and price before building the URL.

Requirements:
    pip install requests beautifulsoup4

Usage:
    Edit GROCERY_LIST below, then:
        python walmart_cart.py

    Or import and call:
        from walmart_cart import build_walmart_cart_url
        url = build_walmart_cart_url(["milk", "eggs", "bread"])
"""

import json
import re
import time
import urllib.parse
import webbrowser

import requests
from bs4 import BeautifulSoup

# ─── CONFIGURE YOUR GROCERY LIST HERE ────────────────────────────────────────
GROCERY_LIST = [
    "whole milk gallon",
    "large eggs dozen",
    "sourdough bread",
    "cheddar cheese",
    "chicken breast",
    "romaine lettuce",
    "roma tomatoes",
    "orange juice",
    "skippy peanut butter",
]
# ─────────────────────────────────────────────────────────────────────────────

OPEN_IN_BROWSER = False   # Set False to just print the URL without opening it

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
CART_URL   = "https://affil.walmart.com/cart/addToCart?items={items}"


def extract_price(item: dict) -> str:
    """
    Pull a human-readable price string from a Walmart search result item dict.
    Walmart stores price data in a few different shapes depending on item type.
    """
    # Shape 1: priceInfo.currentPrice.price (most common for groceries)
    try:
        price = item["priceInfo"]["currentPrice"]["price"]
        unit  = item["priceInfo"]["currentPrice"].get("currencyUnit", "$")
        if price:
            return f"{unit}{float(price):.2f}"
    except (KeyError, TypeError):
        pass

    # Shape 2: priceInfo.linePrice  e.g. "$3.98"
    try:
        line = item["priceInfo"]["linePrice"]
        if line:
            return str(line)
    except (KeyError, TypeError):
        pass

    # Shape 3: top-level "price" float
    try:
        price = item["price"]
        if price:
            return f"${float(price):.2f}"
    except (KeyError, TypeError):
        pass

    return "price unknown"


def extract_items_from_next_data(html: str) -> list:
    """Parse Walmart's __NEXT_DATA__ JSON and return the list of search result items."""
    soup       = BeautifulSoup(html, "html.parser")
    script_tag = soup.find("script", {"id": "__NEXT_DATA__"})
    if not script_tag:
        return []

    try:
        data = json.loads(script_tag.string)
    except json.JSONDecodeError:
        return []

    # Path: props → pageProps → initialData → searchResult → itemStacks[n] → items
    try:
        stacks = (
            data["props"]["pageProps"]["initialData"]
                ["searchResult"]["itemStacks"]
        )
        for stack in stacks:
            items = stack.get("items", [])
            if items:
                return items
    except (KeyError, TypeError, IndexError):
        pass

    return []


def fallback_regex_item_id(html: str):
    """Last-resort: grep raw HTML for the first usItemId or /ip/ URL."""
    m = re.search(r'"usItemId"\s*:\s*"(\d+)"', html)
    if m:
        return m.group(1)
    m = re.search(r'/ip/[^/"]+/(\d+)', html)
    if m:
        return m.group(1)
    return None


def search_item(item_name: str):
    """
    Search Walmart for item_name.
    Returns a dict with keys: id, name, price, url  — or None if not found.
    """
    query = urllib.parse.quote_plus(item_name)
    url   = SEARCH_URL.format(query=query)

    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  [ERROR] Network error for '{item_name}': {e}")
        return None

    html    = resp.text
    results = extract_items_from_next_data(html)

    # Walk results; pick the first one with a valid numeric item ID
    for result in results:
        item_id = str(result.get("usItemId") or result.get("id") or "").strip()
        if not item_id or not item_id.isdigit():
            continue

        name  = result.get("name") or result.get("displayName") or item_name
        price = extract_price(result)
        link  = f"https://www.walmart.com/ip/{item_id}"

        return {"id": item_id, "name": name, "price": price, "url": link}

    # Fallback: regex scrape for item ID (price will be unknown)
    item_id = fallback_regex_item_id(html)
    if item_id:
        return {
            "id":    item_id,
            "name":  item_name,
            "price": "price unknown",
            "url":   f"https://www.walmart.com/ip/{item_id}",
        }

    return None



def build_walmart_cart_url(grocery_list: list, open_browser: bool = OPEN_IN_BROWSER) -> dict:
    """
    Given a list of grocery strings, search Walmart for each, then return
    a single add-to-cart URL containing all found items.
    
    Modified to return a dictionary with rich data for API usage.
    """
    found     = []   # list of result dicts
    not_found = []   # item strings that had no match

    print(f"\n🛒  Building Walmart cart for {len(grocery_list)} item(s)...\n")
    print(f"  {'Item searched':<28}  {'Matched product':<42}  Price")
    print("  " + "-" * 80)

    for item in grocery_list:
        result = search_item(item)
        if result:
            name_trunc = (result["name"][:40] + "…") if len(result["name"]) > 41 else result["name"]
            print(f"  {item:<28}  {name_trunc:<42}  {result['price']}")
            # Give back the original search item as well 
            result["searched_item"] = item
            found.append(result)
        else:
            print(f"  {item:<28}  {'— NOT FOUND —':<42}")
            not_found.append(item)
        time.sleep(1.1)   # be polite; avoids rate-limiting

    print("  " + "-" * 80)

    if not found:
        print("\n  ❌  No items found. Cannot build a cart URL.")
        return {
            "cart_url": "",
            "items_found": 0,
            "total_requested": len(grocery_list),
            "estimated_total": 0.0,
            "found_details": [],
            "not_found": not_found
        }

    # Estimate subtotal (best-effort; some prices may be unknown)
    total = 0.0
    for r in found:
        m = re.search(r"[\d.]+", r["price"])
        if m:
            total += float(m.group())

    ids      = ",".join(r["id"] for r in found)
    cart_url = CART_URL.format(items=ids)

    print(f"\n  Items found : {len(found)} / {len(grocery_list)}")
    if total > 0:
        print(f"  Est. total  : ${total:.2f}  (before tax & fees)")

    print(f"\n  {'='*78}")
    print(f"  ✅  WALMART ADD-TO-CART LINK")
    print(f"  {'='*78}")
    print(f"\n  {cart_url}\n")
    print(f"  {'='*78}\n")

    if not_found:
        print(f"  ⚠️  Items not found — search manually:")
        for nf in not_found:
            print(f"       • {nf}")
        print()

    if open_browser:
        print("  🌐  Opening link in your browser...")
        webbrowser.open(cart_url)

    return {
        "cart_url": cart_url,
        "items_found": len(found),
        "total_requested": len(grocery_list),
        "estimated_total": total,
        "found_details": found,
        "not_found": not_found
    }


if __name__ == "__main__":
    result = build_walmart_cart_url(GROCERY_LIST)
    # the returned result dict holds everything needed