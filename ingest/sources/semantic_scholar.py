import requests

import config
from .base import Source, make_candidate

API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
TIMEOUT = 10
FIELDS = "title,abstract,year,authors,externalIds,openAccessPdf,venue,url"


class SemanticScholarSource(Source):
    name = "semantic_scholar"

    def fetch(self, query, limit=10):
        headers = {"User-Agent": "academic-reading-brief/1.0 (local prototype)"}
        if config.SEMANTIC_SCHOLAR_API_KEY:
            headers["x-api-key"] = config.SEMANTIC_SCHOLAR_API_KEY

        resp = requests.get(
            API_URL,
            params={"query": query, "limit": limit, "fields": FIELDS},
            headers=headers,
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        results = resp.json().get("data", [])

        candidates = []
        for item in results:
            authors = "; ".join(
                a.get("name", "") for a in item.get("authors", []) if a.get("name")
            )
            external_ids = item.get("externalIds") or {}
            oa_pdf = item.get("openAccessPdf") or {}

            candidate = make_candidate(
                title=item.get("title"),
                authors=authors,
                year=item.get("year"),
                source=item.get("venue"),
                doi=external_ids.get("DOI"),
                arxiv_id=external_ids.get("ArXiv"),
                canonical_url=item.get("url"),
                abstract_url=item.get("url"),
                pdf_url=oa_pdf.get("url"),
                publisher_url=item.get("url"),
                abstract=item.get("abstract"),
                doc_type="journal-article",
                origin=self.name,
            )
            if candidate:
                candidates.append(candidate)
        return candidates
