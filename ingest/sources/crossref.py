import requests

from .base import Source, make_candidate

API_URL = "https://api.crossref.org/works"
TIMEOUT = 10


def _year_from_item(item):
    for key in ("published-print", "published-online", "published", "issued"):
        parts = (item.get(key) or {}).get("date-parts")
        if parts and parts[0]:
            return parts[0][0]
    return None


def _page_count(item):
    page = item.get("page")
    if not page or "-" not in page:
        return None
    try:
        start, end = page.split("-", 1)
        return max(1, int(end) - int(start) + 1)
    except ValueError:
        return None


class CrossrefSource(Source):
    name = "crossref"

    def fetch(self, query, limit=10):
        resp = requests.get(
            API_URL,
            params={"query": query, "rows": limit},
            headers={"User-Agent": "academic-reading-brief/1.0 (mailto:none@example.com)"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        items = resp.json().get("message", {}).get("items", [])

        candidates = []
        for item in items:
            titles = item.get("title") or []
            if not titles:
                continue
            authors = "; ".join(
                f"{a.get('given', '')} {a.get('family', '')}".strip()
                for a in item.get("author", [])
                if a.get("family")
            )
            container = item.get("container-title") or []

            candidate = make_candidate(
                title=titles[0],
                authors=authors,
                year=_year_from_item(item),
                source=container[0] if container else None,
                doi=item.get("DOI"),
                canonical_url=item.get("URL"),
                abstract_url=item.get("URL"),
                pdf_url=None,  # Crossref rarely exposes a direct OA PDF; resolve via Unpaywall.
                publisher_url=item.get("URL"),
                abstract=item.get("abstract"),
                doc_type=item.get("type"),
                page_count=_page_count(item),
                origin=self.name,
            )
            if candidate:
                candidates.append(candidate)
        return candidates
