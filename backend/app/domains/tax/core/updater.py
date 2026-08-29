import hashlib
import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from app.models.tax import TaxUpdateCandidate
from app.domains.tax.core.repository import TaxRepository


KEYWORDS = [
    ("APIT", ("apit", "advance personal income tax")),
    ("WHT", ("wht", "withholding tax")),
    ("VAT", ("vat", "value added tax")),
    ("SSCL", ("sscl", "social security contribution levy")),
    ("INCOME_TAX", ("income tax", "inland revenue act")),
]


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href = None
        self.text = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self.href = dict(attrs).get("href")
            self.text = []

    def handle_data(self, data):
        if self.href is not None:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.href is not None:
            title = " ".join("".join(self.text).split())
            if title:
                self.links.append((title, self.href))
            self.href = None
            self.text = []


def _identify(text):
    lower = (text or "").lower()
    for code, keys in KEYWORDS:
        if any(key in lower for key in keys):
            return code
    return None


def _hints(text):
    return {
        "percentages": sorted(set(re.findall(r"\b\d+(?:\.\d+)?\s*%", text or ""))),
        "dates": sorted(set(re.findall(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b", text or ""))),
    }


class IRDCollector:
    def fetch(self, url, timeout=20):
        request = Request(url, headers={"User-Agent": "SMEGROW-TaxMonitor/1.0"})
        with urlopen(request, timeout=timeout) as response:
            return response.read().decode(
                response.headers.get_content_charset() or "utf-8",
                errors="replace",
            )

    def discover(self, source_url, html=None):
        html = html if html is not None else self.fetch(source_url)
        parser = _Links()
        parser.feed(html)
        output = []
        seen = set()

        for title, href in parser.links:
            url = urljoin(source_url, href)
            tax_code = _identify(f"{title} {url}")
            if not tax_code:
                continue

            content_hash = hashlib.sha256(f"{title}|{url}".encode()).hexdigest()
            if content_hash in seen:
                continue

            seen.add(content_hash)
            output.append(
                {
                    "title": title,
                    "url": url,
                    "tax_code": tax_code,
                    "content_hash": content_hash,
                    "hints": _hints(title),
                }
            )

        return output


class TaxUpdateService:
    def __init__(self):
        self.repo = TaxRepository()
        self.collector = IRDCollector()

    def check(self, db):
        created = 0
        errors = []
        checked = 0

        for source in self.repo.sources(db):
            checked += 1
            try:
                html = self.collector.fetch(source.url)
                for discovered in self.collector.discover(source.url, html):
                    if self.repo.candidate_hash(db, discovered["content_hash"]):
                        continue

                    db.add(
                        TaxUpdateCandidate(
                            source_id=source.source_id,
                            tax_code=discovered["tax_code"],
                            source_url=discovered["url"],
                            document_title=discovered["title"],
                            content_hash=discovered["content_hash"],
                            extracted_payload=discovered["hints"],
                            status="PENDING_REVIEW",
                        )
                    )
                    created += 1

                db.flush()
            except Exception as exc:
                errors.append({"source": source.url, "error": str(exc)})

        db.commit()
        return {
            "checked_sources": checked,
            "new_candidates": created,
            "errors": errors,
        }


update_service = TaxUpdateService()
