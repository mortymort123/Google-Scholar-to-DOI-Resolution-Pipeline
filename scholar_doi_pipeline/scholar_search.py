"""
Google Scholar Integration Module

Provides functions to search Google Scholar using the scholarly library with
proxy support for reliable scraping.
"""

import os
import time
import random
import logging
from typing import Optional
from scholarly import scholarly, ProxyGenerator
from tqdm import tqdm

# Initialize logger
logger = logging.getLogger("scholar_doi_pipeline")

# Load configuration
try:
    from .config import (
        PROXY_METHOD,
        SCRAPERAPI_KEY,
        LUMINATI_USERNAME,
        LUMINATI_PASSWORD,
        LUMINATI_HOST,
        LUMINATI_PORT,
        SCHOLAR_DELAY_MIN,
        SCHOLAR_DELAY_MAX
    )
except ImportError:
    # Fall back to environment variables with defaults
    PROXY_METHOD = os.getenv("PROXY_METHOD", "none")
    SCRAPERAPI_KEY = os.getenv("SCRAPERAPI_KEY", "")
    LUMINATI_USERNAME = os.getenv("LUMINATI_USERNAME", "")
    LUMINATI_PASSWORD = os.getenv("LUMINATI_PASSWORD", "")
    LUMINATI_HOST = os.getenv("LUMINATI_HOST", "zproxy.lum-superproxy.io")
    LUMINATI_PORT = int(os.getenv("LUMINATI_PORT", "22225"))
    SCHOLAR_DELAY_MIN = float(os.getenv("SCHOLAR_DELAY_MIN", "1.5"))
    SCHOLAR_DELAY_MAX = float(os.getenv("SCHOLAR_DELAY_MAX", "4.0"))


def setup_proxies(method: str = None) -> None:
    """
    Set up proxy configuration for Google Scholar scraping.

    Args:
        method: Proxy method to use. Options:
            - "free": Use free proxy rotation (unreliable)
            - "scraperapi": Use ScraperAPI service (requires API key)
            - "luminati": Use Luminati/Bright Data proxies (requires credentials)
            - "none": No proxy (may get rate-limited quickly)
            If None, uses PROXY_METHOD from config

    Raises:
        ValueError: If proxy method requires credentials that aren't configured
    """
    if method is None:
        method = PROXY_METHOD

    method = method.lower()

    if method == "none":
        logger.info("No proxy configured - using direct connection")
        return

    pg = ProxyGenerator()

    if method == "free":
        logger.info("Setting up free proxy rotation...")
        pg.FreeProxies()
        scholarly.use_proxy(pg)
        logger.info("✓ Free proxies configured")

    elif method == "scraperapi":
        if not SCRAPERAPI_KEY:
            raise ValueError(
                "ScraperAPI key not configured. "
                "Set SCRAPERAPI_KEY in config.py or environment variables."
            )
        logger.info("Setting up ScraperAPI proxy...")
        pg.ScraperAPI(SCRAPERAPI_KEY)
        scholarly.use_proxy(pg)
        logger.info("✓ ScraperAPI proxy configured")

    elif method == "luminati":
        if not all([LUMINATI_USERNAME, LUMINATI_PASSWORD]):
            raise ValueError(
                "Luminati credentials not configured. "
                "Set LUMINATI_USERNAME and LUMINATI_PASSWORD in config.py or environment."
            )
        logger.info("Setting up Luminati proxy...")
        pg.Luminati(LUMINATI_USERNAME, LUMINATI_PASSWORD, LUMINATI_HOST, LUMINATI_PORT)
        scholarly.use_proxy(pg)
        logger.info("✓ Luminati proxy configured")

    else:
        raise ValueError(
            f"Unknown proxy method: {method}. "
            f"Valid options: 'free', 'scraperapi', 'luminati', 'none'"
        )


def extract_metadata(paper: dict) -> dict:
    """
    Extract and clean metadata from a scholarly paper object.

    Args:
        paper: Paper dictionary from scholarly library

    Returns:
        Dictionary with cleaned metadata:
        {
            "title": str,
            "authors": list[str],
            "year": str,
            "venue": str,
            "abstract": str,
            "url": str,
            "eprint_url": str,
            "num_citations": int
        }
    """
    # Extract authors as list of strings
    authors = []
    if "bib" in paper and "author" in paper["bib"]:
        author_data = paper["bib"]["author"]
        if isinstance(author_data, list):
            authors = author_data
        elif isinstance(author_data, str):
            authors = [author_data]

    # Build metadata dict
    metadata = {
        "title": paper.get("bib", {}).get("title", ""),
        "authors": authors,
        "year": paper.get("bib", {}).get("pub_year", ""),
        "venue": paper.get("bib", {}).get("venue", ""),
        "abstract": paper.get("bib", {}).get("abstract", ""),
        "url": paper.get("pub_url", ""),
        "eprint_url": paper.get("eprint_url", ""),
        "num_citations": paper.get("num_citations", 0)
    }

    return metadata


def search_google_scholar(
    query: str,
    max_results: int = 10,
    delay_range: Optional[tuple] = None
) -> list[dict]:
    """
    Search Google Scholar and return paper metadata.

    Args:
        query: Search query string
        max_results: Maximum number of papers to retrieve
        delay_range: Tuple of (min, max) delay in seconds between papers.
                     Defaults to (SCHOLAR_DELAY_MIN, SCHOLAR_DELAY_MAX)

    Returns:
        List of paper metadata dictionaries

    Example:
        >>> papers = search_google_scholar("attention mechanism", max_results=5)
        >>> len(papers)
        5
    """
    if delay_range is None:
        delay_range = (SCHOLAR_DELAY_MIN, SCHOLAR_DELAY_MAX)

    logger.info(f"Searching Google Scholar for: '{query}' (max {max_results} papers)")

    results = []
    search_query = scholarly.search_pubs(query)

    # Use tqdm for progress bar
    with tqdm(total=max_results, desc="Fetching papers", unit="paper") as pbar:
        for i, paper in enumerate(search_query):
            if i >= max_results:
                break

            try:
                # Extract metadata
                metadata = extract_metadata(paper)
                results.append(metadata)

                logger.debug(f"Fetched: {metadata['title'][:50]}...")

                pbar.update(1)

                # Add random delay to appear human-like and avoid rate limiting
                # Skip delay on last paper
                if i < max_results - 1:
                    delay = random.uniform(*delay_range)
                    time.sleep(delay)

            except Exception as e:
                logger.warning(f"Failed to extract paper {i+1}: {str(e)}")
                continue

    logger.info(f"✓ Fetched {len(results)} papers from Google Scholar")
    return results
