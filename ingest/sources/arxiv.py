import xml.etree.ElementTree as ET

import requests

from .base import Source, make_candidate

API_URL = "http://export.arxiv.org/api/query"
TIMEOUT = 10
ATOM_NS = "{http://www.w3.org/2005/Atom}"


class ArxivSource(Source):
    name = "arxiv"

    def fetch(self, query, limit=10):
        resp = requests.get(
            API_URL,
            params={
                "search_query": f"all:{query}",
                "start": 0,
                "max_results": limit,
                "sortBy": "relevance",
                "sortOrder": "descending",
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        root = ET.fromstring(resp.content)

        candidates = []
        for entry in root.findall(f"{ATOM_NS}entry"):
            title = (entry.findtext(f"{ATOM_NS}title") or "").strip().replace("\n", " ")
            summary = (entry.findtext(f"{ATOM_NS}summary") or "").strip().replace("\n", " ")
            authors = "; ".join(
                (a.findtext(f"{ATOM_NS}name") or "").strip()
                for a in entry.findall(f"{ATOM_NS}author")
            )
            published = entry.findtext(f"{ATOM_NS}published") or ""
            year = int(published[:4]) if published[:4].isdigit() else None
            abs_url = entry.findtext(f"{ATOM_NS}id")
            arxiv_id = None
            if abs_url and "/abs/" in abs_url:
                arxiv_id = abs_url.rsplit("/abs/", 1)[-1]

            pdf_url = None
            for link in entry.findall(f"{ATOM_NS}link"):
                if link.get("title") == "pdf" or link.get("type") == "application/pdf":
                    pdf_url = link.get("href")

            candidate = make_candidate(
                title=title,
                authors=authors,
                year=year,
                source="arXiv preprint",
                arxiv_id=arxiv_id,
                canonical_url=abs_url,
                abstract_url=abs_url,
                pdf_url=pdf_url,
                publisher_url=abs_url,
                abstract=summary,
                doc_type="preprint",
                origin=self.name,
            )
            if candidate:
                candidates.append(candidate)
        return candidates
