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


def _dedupe_authors(names):
    """OpenAlex works that represent edited volumes (e.g. handbooks) can
    list the same editor once per chapter, producing 'Sawyer; Sawyer;
    Sawyer' in the raw authorship list. Collapse consecutive-or-not
    duplicates while preserving first-seen order."""
    seen = set()
    unique = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            unique.append(name)
    return unique


def _page_count_from_biblio(biblio):
    """Only trust a first/last page pair as a real page count when the
    pages actually differ. Many journals (Elsevier especially) use an
    'article number' as both first_page and last_page, which would
    otherwise look like a genuine 1-page document and produce a
    nonsensical reading-time estimate."""
    try:
        first_page = int(biblio.get("first_page"))
        last_page = int(biblio.get("last_page"))
    except (TypeError, ValueError):
        return None
    if last_page <= first_page:
        return None
    return last_page - first_page + 1


def _direct_pdf_url(item):
    """Only ever returns a URL OpenAlex explicitly marks as a PDF file --
    never a landing page. open_access.oa_url is documented as 'could be a
    PDF or an HTML landing page', so it is deliberately NOT used here.

    Even the dedicated pdf_url field is occasionally wrong for hybrid-OA
    publisher records (observed for at least one Elsevier article, where
    OpenAlex's own pdf_url was just the doi.org resolver link) -- a
    doi.org URL is a redirect to a landing page, never a raw file, so it
    is rejected here even when OpenAlex labels it as a pdf_url."""
    for location in (item.get("best_oa_location"), item.get("primary_location")):
        if not location or not location.get("is_oa"):
            continue
        pdf_url = location.get("pdf_url")
        if pdf_url and "doi.org/" not in pdf_url:
            return pdf_url
    return None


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
            authors = "; ".join(_dedupe_authors(
                a.get("author", {}).get("display_name", "")
                for a in item.get("authorships", [])
                if a.get("author", {}).get("display_name")
            ))
            doi = item.get("doi")
            if doi:
                doi = doi.replace("https://doi.org/", "")
            primary_location = item.get("primary_location") or {}
            best_oa_location = item.get("best_oa_location") or {}
            source_info = primary_location.get("source") or {}
            biblio = item.get("biblio") or {}

            candidate = make_candidate(
                title=item.get("title"),
                authors=authors,
                year=item.get("publication_year"),
                source=source_info.get("display_name"),
                doi=doi,
                canonical_url=item.get("id"),
                abstract_url=primary_location.get("landing_page_url") or item.get("id"),
                pdf_url=_direct_pdf_url(item),
                publisher_url=(
                    best_oa_location.get("landing_page_url")
                    or primary_location.get("landing_page_url")
                ),
                abstract=_reconstruct_abstract(item.get("abstract_inverted_index")),
                doc_type=item.get("type"),
                page_count=_page_count_from_biblio(biblio),
                origin=self.name,
            )
            if candidate:
                candidates.append(candidate)
        return candidates
