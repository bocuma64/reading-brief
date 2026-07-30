import requests

import config
from .base import Source, make_candidate

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
TIMEOUT = 10


class PubMedSource(Source):
    name = "pubmed"

    def fetch(self, query, limit=10):
        params = {"db": "pubmed", "term": query, "retmax": limit, "retmode": "json"}
        if config.PUBMED_API_KEY:
            params["api_key"] = config.PUBMED_API_KEY

        search_resp = requests.get(ESEARCH_URL, params=params, timeout=TIMEOUT)
        search_resp.raise_for_status()
        ids = search_resp.json().get("esearchresult", {}).get("idlist", [])
        if not ids:
            return []

        summary_params = {"db": "pubmed", "id": ",".join(ids), "retmode": "json"}
        if config.PUBMED_API_KEY:
            summary_params["api_key"] = config.PUBMED_API_KEY
        summary_resp = requests.get(ESUMMARY_URL, params=summary_params, timeout=TIMEOUT)
        summary_resp.raise_for_status()
        result = summary_resp.json().get("result", {})

        candidates = []
        for pmid in ids:
            item = result.get(pmid)
            if not item:
                continue
            authors = "; ".join(
                a.get("name", "") for a in item.get("authors", []) if a.get("name")
            )
            pubdate = item.get("pubdate", "")
            year = None
            for token in pubdate.split():
                if token.isdigit() and len(token) == 4:
                    year = int(token)
                    break
            doi = None
            for eloc in item.get("articleids", []) or []:
                if eloc.get("idtype") == "doi":
                    doi = eloc.get("value")

            candidate = make_candidate(
                title=item.get("title"),
                authors=authors,
                year=year,
                source=item.get("fulljournalname") or item.get("source"),
                doi=doi,
                canonical_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                abstract_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                pdf_url=None,  # PubMed rarely exposes a direct PDF; resolve via Unpaywall.
                publisher_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                abstract=None,  # esummary does not include abstracts; efetch would be needed.
                doc_type="journal-article",
                origin=self.name,
            )
            if candidate:
                candidates.append(candidate)
        return candidates
