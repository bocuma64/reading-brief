"""Unpaywall resolves a DOI to a legal open-access location. It is not a
search source -- it's used by the pipeline to fill in pdf_url for
candidates that have a DOI but no confirmed OA PDF yet."""

import requests

import config

API_URL = "https://api.unpaywall.org/v2/{doi}"
TIMEOUT = 10


def resolve_oa_pdf(doi):
    """Returns (pdf_url, landing_page_url) or (None, None). Never raises --
    a failed lookup should degrade to 'no PDF available', not break ingestion."""
    if not doi or not config.UNPAYWALL_EMAIL:
        return None, None
    try:
        resp = requests.get(
            API_URL.format(doi=doi),
            params={"email": config.UNPAYWALL_EMAIL},
            timeout=TIMEOUT,
        )
        if resp.status_code != 200:
            return None, None
        data = resp.json()
    except (requests.RequestException, ValueError):
        return None, None

    best = data.get("best_oa_location") or {}
    pdf_url = best.get("url_for_pdf") or (best.get("url") if best.get("url", "").endswith(".pdf") else None)
    if pdf_url and "doi.org/" in pdf_url:
        pdf_url = None  # a doi.org URL is a resolver redirect, never a raw file
    landing_page = best.get("url_for_landing_page") or best.get("url")
    return pdf_url, landing_page
