"""Filter, rank, and format scraped listings."""

from __future__ import annotations

from dataclasses import dataclass

from .filters import Classification, classify
from .scraper import Listing


@dataclass
class Ranked:
    listing: Listing
    classification: Classification

    @property
    def sort_key(self) -> tuple[int, int]:
        # primary: price ascending (None goes last); secondary: prefer pure-DDR5
        price = self.listing.price_cad if self.listing.price_cad is not None else 10**9
        ddr4_penalty = 1 if self.classification.ddr4 else 0
        return (price, ddr4_penalty)


def rank(listings: list[Listing]) -> list[Ranked]:
    ranked: list[Ranked] = []
    for l in listings:
        text = " ".join(filter(None, [l.title, l.description or ""]))
        cls = classify(text)
        if cls.matches:
            ranked.append(Ranked(listing=l, classification=cls))
    ranked.sort(key=lambda r: r.sort_key)
    return ranked


def to_markdown(ranked: list[Ranked]) -> str:
    if not ranked:
        return "_No matching listings found._\n"
    lines = [
        "| # | Price (CAD) | CPU | RAM | Title | Location | Link |",
        "| - | ----------- | --- | --- | ----- | -------- | ---- |",
    ]
    for i, r in enumerate(ranked, 1):
        price = f"${r.listing.price_cad:,}" if r.listing.price_cad is not None else "?"
        ram = "DDR5"
        if r.classification.ddr4:
            ram += " (+DDR4 mentioned)"
        title = (r.listing.title or "").replace("|", "\\|")[:80]
        location = (r.listing.location or "").replace("|", "\\|")[:40]
        lines.append(
            f"| {i} | {price} | {r.classification.cpu} | {ram} | {title} | {location} | {r.listing.url} |"
        )
    return "\n".join(lines) + "\n"
