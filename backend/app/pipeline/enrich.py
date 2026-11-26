"""Step 3: enrich the extracted indicators.

STUB: the interface is fixed; the lookups are not built yet.

To build (see docs/project-document.md, "Pipeline", step 3):
- Domain age via WHOIS / RDAP.
- Look-alike check against the official bank domain allow-list in
  app/data/bank_domains.json (edit distance + homoglyphs).
- Google Safe Browsing / VirusTotal for URLs.
- How many earlier reports the internal DB has for each phone, account or URL.

Every lookup must fail soft: a timeout or error leaves that field empty, it never
blocks the reply. Never open a forwarded link from the server's own network.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.pipeline.extract import ExtractedFacts

REPORTS_FOR_INSTANT_HIGH = 5  # an indicator reported this often is High at once (doc, step 3)


@dataclass(frozen=True)
class Enrichment:
    # domain -> the official domain it imitates
    lookalike_domains: dict[str, str] = field(default_factory=dict)
    domain_age_days: dict[str, int] = field(default_factory=dict)
    unsafe_urls: list[str] = field(default_factory=list)  # flagged by Safe Browsing / VirusTotal
    # indicator value -> number of earlier reports
    report_counts: dict[str, int] = field(default_factory=dict)

    def frequently_reported(self) -> list[str]:
        return [v for v, n in self.report_counts.items() if n >= REPORTS_FOR_INSTANT_HIGH]


async def enrich(facts: ExtractedFacts) -> Enrichment:
    """Return what we know about the indicators. Currently returns nothing (stub)."""
    del facts
    return Enrichment()
