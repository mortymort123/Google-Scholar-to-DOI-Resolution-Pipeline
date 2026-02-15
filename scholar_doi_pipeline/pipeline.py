"""
Pipeline Orchestration Module

Combines Google Scholar search with CrossRef DOI resolution and provides
export functionality for results.
"""

import os
import json
import time
import random
import logging
from typing import Optional
import pandas as pd

from .scholar_search import search_google_scholar, setup_proxies
from .crossref_resolver import resolve_doi

# Initialize logger
logger = logging.getLogger("scholar_doi_pipeline")

# Load configuration
try:
    from .config import (
        DEFAULT_MATCH_THRESHOLD,
        SCHOLAR_DELAY_MIN,
        SCHOLAR_DELAY_MAX,
        CROSSREF_DELAY_MIN,
        CROSSREF_DELAY_MAX
    )
except ImportError:
    DEFAULT_MATCH_THRESHOLD = float(os.getenv("DEFAULT_MATCH_THRESHOLD", "0.90"))
    SCHOLAR_DELAY_MIN = float(os.getenv("SCHOLAR_DELAY_MIN", "1.5"))
    SCHOLAR_DELAY_MAX = float(os.getenv("SCHOLAR_DELAY_MAX", "4.0"))
    CROSSREF_DELAY_MIN = float(os.getenv("CROSSREF_DELAY_MIN", "0.5"))
    CROSSREF_DELAY_MAX = float(os.getenv("CROSSREF_DELAY_MAX", "1.5"))


def scholar_to_doi(
    query: str,
    max_papers: int = 20,
    match_threshold: float = None,
    delay_range: Optional[tuple] = None,
    use_proxies: str = "none"
) -> list[dict]:
    """
    Search Google Scholar and resolve DOIs for found papers.

    This is the main pipeline function that orchestrates the entire workflow:
    1. Set up proxies for Google Scholar
    2. Search Google Scholar for papers
    3. Resolve DOI for each paper using CrossRef
    4. Return enriched results with both Scholar and CrossRef data

    Args:
        query: Search query string
        max_papers: Maximum number of papers to fetch from Scholar
        match_threshold: Levenshtein similarity threshold for DOI matching
        delay_range: Tuple of (min, max) delay for Scholar requests
        use_proxies: Proxy method ("none", "free", "scraperapi", "luminati")

    Returns:
        List of dictionaries with combined Scholar + CrossRef metadata:
        {
            # From Google Scholar
            "title": str,
            "authors": list[str],
            "year": str,
            "venue": str,
            "abstract": str,
            "url": str,
            "eprint_url": str,
            "num_citations": int,
            # From CrossRef
            "doi": str or None,
            "doi_url": str or None,
            "doi_match": bool,
            "doi_similarity": float or None,
            "crossref_title": str or None
        }

    Example:
        >>> results = scholar_to_doi("transformer attention", max_papers=5)
        >>> matched = [r for r in results if r['doi_match']]
        >>> print(f"Matched {len(matched)}/5 papers")
    """
    if match_threshold is None:
        match_threshold = DEFAULT_MATCH_THRESHOLD

    if delay_range is None:
        delay_range = (SCHOLAR_DELAY_MIN, SCHOLAR_DELAY_MAX)

    logger.info("=" * 70)
    logger.info("Starting Scholar → DOI Pipeline")
    logger.info(f"Query: '{query}'")
    logger.info(f"Max papers: {max_papers}")
    logger.info(f"Match threshold: {match_threshold:.2f}")
    logger.info(f"Proxy method: {use_proxies}")
    logger.info("=" * 70)

    # Step 1: Set up proxies
    try:
        setup_proxies(use_proxies)
    except Exception as e:
        logger.error(f"Proxy setup failed: {str(e)}")
        raise

    # Step 2: Search Google Scholar
    logger.info("\n[Step 1/2] Searching Google Scholar...")
    papers = search_google_scholar(query, max_results=max_papers, delay_range=delay_range)

    if not papers:
        logger.warning("No papers found on Google Scholar")
        return []

    # Step 3: Resolve DOIs for each paper
    logger.info(f"\n[Step 2/2] Resolving DOIs for {len(papers)} papers...")

    enriched_results = []
    matched_count = 0

    for i, paper in enumerate(papers, 1):
        logger.info(f"\nProcessing {i}/{len(papers)}: {paper['title'][:60]}...")

        # Resolve DOI
        doi_result = resolve_doi(
            title=paper['title'],
            authors=paper.get('authors', []),
            year=paper.get('year'),
            threshold=match_threshold
        )

        # Build enriched result
        enriched = {
            # Scholar metadata
            "title": paper['title'],
            "authors": paper['authors'],
            "year": paper['year'],
            "venue": paper['venue'],
            "abstract": paper['abstract'],
            "url": paper['url'],
            "eprint_url": paper['eprint_url'],
            "num_citations": paper['num_citations'],
            # DOI metadata
            "doi": None,
            "doi_url": None,
            "doi_match": False,
            "doi_similarity": None,
            "crossref_title": None
        }

        if doi_result:
            enriched["doi"] = doi_result['doi']
            enriched["doi_url"] = doi_result['doi_url']
            enriched["doi_match"] = doi_result['match']
            enriched["doi_similarity"] = doi_result['similarity_score']
            enriched["crossref_title"] = doi_result['crossref_title']

            if doi_result['match']:
                matched_count += 1

        enriched_results.append(enriched)

        # Add delay before next CrossRef request (except for last paper)
        if i < len(papers):
            delay = random.uniform(CROSSREF_DELAY_MIN, CROSSREF_DELAY_MAX)
            time.sleep(delay)

    # Summary
    match_rate = (matched_count / len(papers) * 100) if papers else 0
    logger.info("\n" + "=" * 70)
    logger.info("Pipeline Complete!")
    logger.info(f"DOI Resolution: {matched_count}/{len(papers)} papers matched ({match_rate:.1f}%)")
    logger.info("=" * 70)

    return enriched_results


def export_results(
    results: list[dict],
    filename: str = "scholar_results",
    output_dir: str = "output"
) -> pd.DataFrame:
    """
    Export results to CSV and JSON formats.

    Args:
        results: List of enriched paper dictionaries from scholar_to_doi()
        filename: Output filename without extension
        output_dir: Directory to save files (default: "output")

    Returns:
        pandas DataFrame with the results

    Example:
        >>> results = scholar_to_doi("quantum computing", max_papers=10)
        >>> df = export_results(results, "quantum_papers")
        >>> print(f"Saved to output/quantum_papers.csv and .json")
    """
    if not results:
        logger.warning("No results to export")
        return pd.DataFrame()

    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)

    # Convert to DataFrame
    df = pd.DataFrame(results)

    # Prepare file paths
    csv_path = os.path.join(output_dir, f"{filename}.csv")
    json_path = os.path.join(output_dir, f"{filename}.json")

    # Export to CSV
    # Convert list columns to strings for CSV compatibility
    df_csv = df.copy()
    df_csv['authors'] = df_csv['authors'].apply(lambda x: '; '.join(x) if x else '')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8')
    logger.info(f"✓ Exported CSV: {csv_path}")

    # Export to JSON (preserves list structure)
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    logger.info(f"✓ Exported JSON: {json_path}")

    # Print summary statistics
    total_papers = len(results)
    matched_papers = sum(1 for r in results if r['doi_match'])
    match_rate = (matched_papers / total_papers * 100) if total_papers > 0 else 0

    logger.info("\n" + "=" * 70)
    logger.info("Export Summary")
    logger.info("=" * 70)
    logger.info(f"Total papers: {total_papers}")
    logger.info(f"DOI matched: {matched_papers} ({match_rate:.1f}%)")
    logger.info(f"DOI not found: {total_papers - matched_papers}")
    logger.info("=" * 70)

    return df
