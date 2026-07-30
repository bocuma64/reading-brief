import requests

from .base import Source, make_candidate

API_URL = "https://api.openalex.org/works"
TIMEOUT = 10


def _reconstruct_abstract(inverted_index):
    if not inverted_index:
        return None
    positions = {}
    for word, idxs in inverted_index.items():
        for i in idxs:
            positions[i] = word
    if not positions:
        return None
    return " ".join(positions[i] for i in sorted(positions))


class OpenAlexSource(Source):
    name = "openalex"

    def fetch(self, query, limit=10):
        resp = requests.get(
            API_URL,
            params={"search": query, "per-page": limit, "sort": "relevance_score:desc"},
            headers={"User-Agent": "academic-reading-brief/1.0 (local prototype)"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])

        candidates = []
        for item in results:
            authors = "; ".join(
                a.get("author", {}).get("display_name", "")
                for a in item.get("authorships", [])
                if a.get("author", {}).get("display_name")
            )
            doi = item.get("doi")
            if doi:
                doi = doi.replace("https://doi.org/", "")
            primary_location = item.get("primary_location") or {}
            source_info = primary_location.get("source") or {}
            oa = item.get("open_access") or {}
            biblio = item.get("biblio") or {}
            page_count = None
            try:
                first_page = int(biblio.get("first_page"))
                last_page = int(biblio.get("last_page"))
                page_count = max(1, last_page - first_page + 1)
            except (TypeError, ValueError):
                page_count = None

            candidate = make_candidate(
                title=item.get("title"),
                authors=authors,
                year=item.get("publication_year"),
                source=source_info.get("display_name"),
                doi=doi,
                canonical_url=item.get("id"),
                abstract_url=primary_location.get("landing_page_url") or item.get("id"),
                pdf_url=oa.get("oa_url") if oa.get("is_oa") else None,
                publisher_url=primary_location.get("landing_page_url"),
                abstract=_reconstruct_abstract(item.get("abstract_inverted_index")),
                doc_type=item.get("type"),
                page_count=page_count,
                origin=self.name,
            )
            if candidate:
                candidates.append(candidate)
        return candidates
