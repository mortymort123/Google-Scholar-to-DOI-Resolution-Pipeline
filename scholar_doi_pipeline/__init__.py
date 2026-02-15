"""
Google Scholar to DOI Resolution Pipeline

A package for fetching papers from Google Scholar and resolving their DOIs
using CrossRef API with fuzzy title matching.
"""

__version__ = "0.1.0"

# Import main API functions for convenient access
from .pipeline import scholar_to_doi, export_results
from .crossref_resolver import resolve_doi
from .scholar_search import search_google_scholar, setup_proxies
from .utils import normalize_title, setup_logging

__all__ = [
    'scholar_to_doi',
    'export_results',
    'resolve_doi',
    'search_google_scholar',
    'setup_proxies',
    'normalize_title',
    'setup_logging',
]
