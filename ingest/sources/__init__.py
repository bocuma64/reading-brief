from .arxiv import ArxivSource
from .crossref import CrossrefSource
from .openalex import OpenAlexSource
from .pubmed import PubMedSource
from .semantic_scholar import SemanticScholarSource

DEFAULT_SOURCES = [
    OpenAlexSource(),
    SemanticScholarSource(),
    CrossrefSource(),
    ArxivSource(),
    PubMedSource(),
]

__all__ = [
    "ArxivSource",
    "CrossrefSource",
    "OpenAlexSource",
    "PubMedSource",
    "SemanticScholarSource",
    "DEFAULT_SOURCES",
]
