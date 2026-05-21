"""Playwright-based Facebook Marketplace scraper.

Scrapes the public, logged-out view of FB Marketplace search results. Marketplace
shows a login modal after a short browse, but the listing cards beneath it are
still in the DOM and can be read.
"""

from __future__ import annotations

import asyncio
import re
import urllib.parse
from dataclasses import asdict, dataclass
from typing import Iterable

from playwright.async_api import (
    BrowserContext,
    Page,
    Playwright,
    TimeoutError as PWTimeout,
    async_playwright,
)

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)

LISTING_URL_RE = re.compile(r"/marketplace/item/(\d+)")
PRICE_RE = re.compile(r"\$\s?([\d,]+)")


@dataclass
class Listing:
    listing_id: str
    url: str
    title: str
    price_cad: int | None
    location: str | None
    description: str | None
    found_via: str  # which query surfaced it


def build_search_url(location: str, query: str, radius_km: int, max_price: int | None) -> str:
    params = {
        "query": query,
        "exact": "false",
        "radius": str(radius_km),
    }
    if max_price is not None:
        params["maxPrice"] = str(max_price)
    return (
        f"https://www.facebook.com/marketplace/{location}/search/?"
        + urllib.parse.urlencode(params)
    )


async def _dismiss_login_modal(page: Page) -> None:
    """FB shows a 'log in to continue' dialog; click the close (X) button if present."""
    selectors = [
        "div[role='dialog'] div[aria-label='Close']",
        "div[role='dialog'] [aria-label='Close']",
    ]
    for sel in selectors:
        try:
            el = await page.query_selector(sel)
            if el:
                await el.click(timeout=1500)
                await page.wait_for_timeout(400)
                return
        except Exception:
            continue


async def _scroll(page: Page, steps: int = 6, pause_ms: int = 700) -> None:
    for _ in range(steps):
        await page.mouse.wheel(0, 4000)
        await page.wait_for_timeout(pause_ms)


async def _parse_cards(page: Page, query: str) -> list[Listing]:
    """Pull listing tiles from the search result page DOM.

    We grab every anchor that points at /marketplace/item/NNN, then walk up to the
    enclosing card to grab title, price, and location text.
    """
    raw = await page.evaluate(
        """
        () => {
          const anchors = Array.from(document.querySelectorAll("a[href*='/marketplace/item/']"));
          const seen = new Set();
          const out = [];
          for (const a of anchors) {
            const href = a.href.split('?')[0];
            if (seen.has(href)) continue;
            seen.add(href);
            const card = a.closest("div[data-virtualized='false']") || a.closest("div") || a;
            const text = (card.innerText || '').trim();
            out.push({ href, text });
          }
          return out;
        }
        """
    )
    listings: list[Listing] = []
    for row in raw:
        href = row["href"]
        m = LISTING_URL_RE.search(href)
        if not m:
            continue
        listing_id = m.group(1)
        text = row["text"] or ""
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

        price = None
        for ln in lines:
            pm = PRICE_RE.search(ln)
            if pm:
                try:
                    price = int(pm.group(1).replace(",", ""))
                except ValueError:
                    price = None
                break

        title = ""
        for ln in lines:
            if not PRICE_RE.match(ln) and not ln.lower().startswith("c$") and len(ln) > 8:
                title = ln
                break
        if not title and lines:
            title = lines[0]

        location = lines[-1] if lines else None

        listings.append(
            Listing(
                listing_id=listing_id,
                url=href,
                title=title,
                price_cad=price,
                location=location,
                description=None,
                found_via=query,
            )
        )
    return listings


async def _fetch_description(context: BrowserContext, listing: Listing) -> None:
    """Open a listing page and pull the description text. Best-effort; failures are silent."""
    page = await context.new_page()
    try:
        await page.goto(listing.url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(1500)
        await _dismiss_login_modal(page)
        body = await page.evaluate("() => document.body.innerText || ''")
        listing.description = (body or "")[:4000]
    except PWTimeout:
        pass
    except Exception:
        pass
    finally:
        await page.close()


async def scrape(
    location: str,
    queries: Iterable[str],
    radius_km: int,
    max_price: int | None,
    headless: bool,
    fetch_details: bool,
    debug_dir: str | None = None,
) -> list[Listing]:
    queries = list(queries)
    by_id: dict[str, Listing] = {}

    async with async_playwright() as pw:  # type: Playwright
        browser = await pw.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(user_agent=UA, locale="en-CA")
        page = await context.new_page()

        for idx, q in enumerate(queries):
            url = build_search_url(location, q, radius_km, max_price)
            print(f"[scrape] ({idx + 1}/{len(queries)}) {q!r} -> {url}")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(2000)
                await _dismiss_login_modal(page)
                await _scroll(page)
                cards = await _parse_cards(page, q)
                print(f"[scrape]   found {len(cards)} cards")
                if debug_dir:
                    await page.screenshot(path=f"{debug_dir}/search_{idx:02d}_{q.replace(' ', '_')}.png")
                for c in cards:
                    if c.listing_id not in by_id:
                        by_id[c.listing_id] = c
            except Exception as e:
                print(f"[scrape]   error: {e}")
                continue
            await page.wait_for_timeout(1200)

        if fetch_details:
            for i, listing in enumerate(by_id.values()):
                if i and i % 5 == 0:
                    await asyncio.sleep(1.0)
                await _fetch_description(context, listing)

        await context.close()
        await browser.close()

    return list(by_id.values())


def listing_to_dict(listing: Listing) -> dict:
    return asdict(listing)
