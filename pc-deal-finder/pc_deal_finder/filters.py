"""Text classifiers for CPU/RAM detection in marketplace listings."""

from __future__ import annotations

import re
from dataclasses import dataclass

INTEL_PATTERN = re.compile(
    r"\bi[79][\s\-]?(?P<sku>1(?:4700|4900))(?P<suffix>kf|k|f)?\b",
    re.IGNORECASE,
)
AMD_PATTERN = re.compile(
    r"\b(?P<sku>7800x3d|7950x3d|9800x3d|9950x3d)\b",
    re.IGNORECASE,
)
DDR5_PATTERN = re.compile(r"\bddr[\s\-]?5\b", re.IGNORECASE)
DDR4_PATTERN = re.compile(r"\bddr[\s\-]?4\b", re.IGNORECASE)


@dataclass
class Classification:
    cpu: str | None
    ddr5: bool
    ddr4: bool

    @property
    def matches(self) -> bool:
        return self.cpu is not None and self.ddr5


def classify(text: str) -> Classification:
    intel = INTEL_PATTERN.search(text)
    amd = AMD_PATTERN.search(text)

    cpu: str | None = None
    if intel:
        sku = intel.group("sku")
        suffix = (intel.group("suffix") or "").upper()
        prefix = "i9" if sku == "14900" else "i7"
        cpu = f"{prefix}-{sku}{suffix}"
    elif amd:
        cpu = amd.group("sku").upper()

    return Classification(
        cpu=cpu,
        ddr5=bool(DDR5_PATTERN.search(text)),
        ddr4=bool(DDR4_PATTERN.search(text)),
    )
