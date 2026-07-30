"""Common shape for a fetched candidate paper, and the interface every
source adapter implements. Keeping this tiny on purpose: adding a new
source means writing one function that returns a list of these dicts."""

CANDIDATE_FIELDS = (
    "title", "authors", "year", "source", "doi", "arxiv_id", "canonical_url",
    "abstract_url", "pdf_url", "publisher_url", "abstract", "doc_type",
    "word_count", "page_count", "origin",
)


def make_candidate(**kwargs):
    candidate = {field: kwargs.get(field) for field in CANDIDATE_FIELDS}
    if not candidate.get("title") or not candidate.get("authors"):
        return None
    return candidate


class Source:
    """Subclass and implement fetch(). Any exception during fetch() is
    caught by the pipeline, logged, and treated as zero results -- one
    flaky source should never break the whole ingestion run."""

    name = "unnamed-source"

    def fetch(self, query, limit=10):
        raise NotImplementedError
