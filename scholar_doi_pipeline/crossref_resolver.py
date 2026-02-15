"""
CrossRef DOI Resolution Module

Resolves DOIs for papers using the CrossRef REST API with fuzzy title matching.
"""

import os
import requests
import logging
from typing import Optional
import Levenshtein
from .utils import normalize_title, retry

# CrossRef API endpoint
CROSSREF_API = "https://api.crossref.org/works"

# Load configuration
# Try importing from config.py first, fall back to environment variables
try:
    from .config import (
        CROSSREF_MAILTO,
        DEFAULT_MATCH_THRESHOLD,
        CROSSREF_DELAY_MIN,
        CROSSREF_DELAY_MAX
    )
except ImportError:
    # Fall back to environment variables with defaults
    CROSSREF_MAILTO = os.getenv("CROSSREF_MAILTO", "")
    DEFAULT_MATCH_THRESHOLD = float(os.getenv("DEFAULT_MATCH_THRESHOLD", "0.90"))
    CROSSREF_DELAY_MIN = float(os.getenv("CROSSREF_DELAY_MIN", "0.5"))
    CROSSREF_DELAY_MAX = float(os.getenv("CROSSREF_DELAY_MAX", "1.5"))

# Initialize logger
logger = logging.getLogger("scholar_doi_pipeline")


@retry(max_attempts=3, backoff=2.0, exceptions=(requests.RequestException,))
def resolve_doi(
    title: str,
    authors: Optional[list[str]] = None,
    year: Optional[str] = None,
    threshold: float = None
) -> Optional[dict]:
    """
    Resolve a DOI for a paper using CrossRef API with fuzzy title matching.

    Queries the CrossRef API with the paper title and optional metadata,
    then uses Levenshtein distance to find the best matching result.

    Args:
        title: The paper title to search for
        authors: Optional list of author names (first author's last name will be used)
        year: Optional publication year
        threshold: Similarity threshold (0.0-1.0). Defaults to DEFAULT_MATCH_THRESHOLD

    Returns:
        Dictionary with DOI information if found, None otherwise:
        {
            "doi": "10.xxxx/xxxxx",
            "doi_url": "https://doi.org/10.xxxx/xxxxx",
            "crossref_title": "Original title from CrossRef",
            "similarity_score": 0.95,
            "match": True,
            "crossref_score": 12.5
        }

    Example:
        >>> result = resolve_doi("Attention Is All You Need", authors=["Vaswani"])
        >>> if result and result['match']:
        ...     print(f"Found DOI: {result['doi']}")
    """
    if threshold is None:
        threshold = DEFAULT_MATCH_THRESHOLD

    # Normalize the input title for comparison
    normalized_input_title = normalize_title(title)

    # Build query parameters
    params = {
        "query.bibliographic": title,
        "rows": 3  # Fetch top 3 results for comparison
    }

    # Add first author's last name if provided
    if authors and len(authors) > 0:
        # Extract last name (assume format "Last" or "First Last")
        first_author = authors[0].strip()
        # Take the last word as the last name
        last_name = first_author.split()[-1]
        params["query.author"] = last_name

    # Set up headers with User-Agent for polite pool
    headers = {}
    if CROSSREF_MAILTO:
        headers["User-Agent"] = f"ScholarDOIPipeline/0.1.0 (mailto:{CROSSREF_MAILTO})"
    else:
        headers["User-Agent"] = "ScholarDOIPipeline/0.1.0"

    try:
        # Make request to CrossRef API
        logger.debug(f"Querying CrossRef for: {title}")
        response = requests.get(CROSSREF_API, params=params, headers=headers, timeout=10)
        response.raise_for_status()

        data = response.json()

        # Check if we got any results
        if "message" not in data or "items" not in data["message"]:
            logger.debug(f"No results from CrossRef for: {title}")
            return None

        items = data["message"]["items"]
        if not items:
            logger.debug(f"Empty results from CrossRef for: {title}")
            return None

        # Find the best matching result using Levenshtein distance
        best_match = None
        best_similarity = 0.0

        for item in items:
            # Extract CrossRef title (may be in different formats)
            crossref_title = None
            if "title" in item and item["title"]:
                crossref_title = item["title"][0]  # Title is a list

            if not crossref_title:
                continue

            # Normalize CrossRef title
            normalized_crossref_title = normalize_title(crossref_title)

            # Calculate Levenshtein similarity ratio
            similarity = Levenshtein.ratio(normalized_input_title, normalized_crossref_title)

            logger.debug(
                f"Comparing with CrossRef result: '{crossref_title}' "
                f"(similarity: {similarity:.3f})"
            )

            # Track best match
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = {
                    "doi": item.get("DOI", ""),
                    "crossref_title": crossref_title,
                    "crossref_score": item.get("score", 0.0),
                    "similarity_score": similarity
                }

        # Check if best match meets threshold
        if best_match and best_similarity >= threshold:
            best_match["doi_url"] = f"https://doi.org/{best_match['doi']}"
            best_match["match"] = True
            logger.info(
                f"✓ DOI found for '{title}': {best_match['doi']} "
                f"(similarity: {best_similarity:.3f})"
            )
            return best_match
        elif best_match:
            # Found result but below threshold
            best_match["doi_url"] = f"https://doi.org/{best_match['doi']}"
            best_match["match"] = False
            logger.warning(
                f"✗ Low confidence match for '{title}': {best_match['doi']} "
                f"(similarity: {best_similarity:.3f} < {threshold:.3f})"
            )
            return best_match
        else:
            logger.info(f"✗ No DOI found for: {title}")
            return None

    except requests.RequestException as e:
        logger.error(f"CrossRef API request failed for '{title}': {str(e)}")
        raise  # Re-raise to trigger retry decorator
    except Exception as e:
        logger.error(f"Unexpected error resolving DOI for '{title}': {str(e)}")
        return None
