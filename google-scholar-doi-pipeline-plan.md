# Google Scholar → DOI Pipeline: Expanded Python Implementation Plan

## Overview

This plan details how to build a Python script that searches Google Scholar for academic papers, extracts metadata, and resolves DOIs via the CrossRef REST API. The pipeline has two core stages and several supporting concerns (proxies, rate-limiting, fuzzy matching, output).

---

## Architecture

```
┌────────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌────────────┐
│  User      │────▶│  Google Scholar  │────▶│  CrossRef API    │────▶│  Output    │
│  Query     │     │  (via scholarly) │     │  (DOI resolution)│     │  CSV/JSON  │
└────────────┘     └──────────────────┘     └──────────────────┘     └────────────┘
                          │                         │
                     ┌────┴────┐              ┌─────┴─────┐
                     │ Proxies │              │  Fuzzy    │
                     │ (Free/  │              │  Title    │
                     │  Paid)  │              │  Matching │
                     └─────────┘              └───────────┘
```

---

## Step 0: Environment & Dependencies

### Required Packages

```bash
pip install scholarly requests python-Levenshtein tqdm
# Optional but recommended:
pip install habanero  # Python wrapper for CrossRef API
pip install pandas    # For structured CSV/Excel output
```

### Key Libraries

| Library | Purpose |
|---------|---------|
| `scholarly` | Scrape Google Scholar (titles, authors, year, citations, URLs) |
| `requests` | HTTP calls to CrossRef REST API |
| `python-Levenshtein` | Fuzzy string matching for title verification |
| `habanero` | (Alternative) Pythonic CrossRef API wrapper |
| `tqdm` | Progress bars for batch processing |
| `pandas` | Export to CSV/Excel |

---

## Step 1: Search Google Scholar

### 1a. Basic Search

Use `scholarly.search_pubs()` to query Google Scholar by keyword, title, or author.

```python
from scholarly import scholarly, ProxyGenerator

def search_google_scholar(query: str, max_results: int = 10) -> list[dict]:
    """
    Search Google Scholar and return a list of paper metadata dicts.
    Each dict contains: title, authors, year, venue, url, citations, abstract snippet.
    """
    results = []
    search_query = scholarly.search_pubs(query)

    for i, paper in enumerate(search_query):
        if i >= max_results:
            break

        bib = paper.get("bib", {})
        results.append({
            "title": bib.get("title", ""),
            "authors": bib.get("author", []),
            "year": bib.get("pub_year", ""),
            "venue": bib.get("venue", ""),
            "abstract": bib.get("abstract", ""),
            "url": paper.get("pub_url", ""),
            "eprint_url": paper.get("eprint_url", ""),
            "num_citations": paper.get("num_citations", 0),
            "scholar_id": paper.get("author_id", []),
        })

    return results
```

### 1b. Proxy Setup (Critical for Scale)

Google Scholar will block your IP after a modest number of automated queries. You must use proxies.

```python
def setup_proxies(method: str = "free") -> None:
    """
    Configure scholarly to route requests through proxies.
    Options: 'free', 'scraperapi', 'luminati'
    """
    pg = ProxyGenerator()

    if method == "free":
        pg.FreeProxies()
    elif method == "scraperapi":
        # ScraperAPI: ~$49/mo for 250k requests
        success = pg.ScraperAPI("YOUR_SCRAPERAPI_KEY")
    elif method == "luminati":
        # Bright Data (Luminati): enterprise-grade
        import os
        pg.Luminati(
            usr=os.getenv("LUMINATI_USER"),
            passwd=os.getenv("LUMINATI_PASS"),
            proxy_port=os.getenv("LUMINATI_PORT"),
        )

    scholarly.use_proxy(pg)
```

### 1c. Advanced Query Options

```python
# Search by exact title
scholarly.search_pubs('allintitle: "Attention Is All You Need"')

# Search by author
scholarly.search_author("Geoffrey Hinton")

# Search publications within a year range
scholarly.search_pubs("deep learning", year_low=2020, year_high=2024)

# Get full details (slower — fills in abstract, BibTeX, etc.)
paper = next(scholarly.search_pubs("Attention Is All You Need"))
filled_paper = scholarly.fill(paper)
```

### 1d. Rate Limiting

```python
import time
import random

def polite_search(query: str, max_results: int = 10, delay_range=(2, 5)):
    """Search with random delays to avoid triggering anti-bot measures."""
    results = []
    search_query = scholarly.search_pubs(query)

    for i, paper in enumerate(search_query):
        if i >= max_results:
            break
        results.append(paper)
        time.sleep(random.uniform(*delay_range))  # Be polite

    return results
```

---

## Step 2: Resolve DOIs via CrossRef

Google Scholar does not provide DOIs. The strategy is to take each paper's title (and optionally authors/year) and query the CrossRef REST API, then verify the match using fuzzy string comparison.

### 2a. CrossRef API Query (using `requests` directly)

```python
import requests
from Levenshtein import ratio as levenshtein_ratio

CROSSREF_API = "https://api.crossref.org/works"

# CrossRef asks you to identify yourself for the "polite pool" (faster responses)
CROSSREF_HEADERS = {
    "User-Agent": "ScholarDOIResolver/1.0 (mailto:your-email@example.com)"
}


def resolve_doi(
    title: str,
    authors: list[str] = None,
    year: str = None,
    threshold: float = 0.90,
) -> dict | None:
    """
    Query CrossRef to find the DOI for a paper given its title.

    Returns a dict with: doi, crossref_title, score, match
    Returns None if no match above threshold is found.
    """
    # Build the query
    params = {
        "query.bibliographic": title,
        "rows": 3,              # Only need top few results
        "select": "DOI,title,author,published-print,published-online,score",
    }

    # Optionally narrow by author
    if authors and len(authors) > 0:
        first_author_last = authors[0].split()[-1]
        params["query.author"] = first_author_last

    try:
        resp = requests.get(
            CROSSREF_API,
            params=params,
            headers=CROSSREF_HEADERS,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as e:
        print(f"  CrossRef error for '{title[:50]}...': {e}")
        return None

    items = data.get("message", {}).get("items", [])
    if not items:
        return None

    # Check the top result against our title using Levenshtein distance
    best = items[0]
    crossref_title = best.get("title", [""])[0]

    similarity = levenshtein_ratio(
        title.lower().strip(),
        crossref_title.lower().strip(),
    )

    return {
        "doi": best.get("DOI"),
        "crossref_title": crossref_title,
        "similarity_score": round(similarity, 4),
        "match": similarity >= threshold,
        "crossref_score": best.get("score"),
    }
```

### 2b. Alternative: Using the `habanero` Library

```python
from habanero import Crossref

cr = Crossref(mailto="your-email@example.com")  # Polite pool


def resolve_doi_habanero(title: str, rows: int = 3) -> dict | None:
    """Same as above but using the habanero wrapper."""
    result = cr.works(query_bibliographic=title, limit=rows, select="DOI,title,score")
    items = result.get("message", {}).get("items", [])

    if not items:
        return None

    best = items[0]
    crossref_title = best.get("title", [""])[0]

    similarity = levenshtein_ratio(
        title.lower().strip(),
        crossref_title.lower().strip(),
    )

    return {
        "doi": best.get("DOI"),
        "crossref_title": crossref_title,
        "similarity_score": round(similarity, 4),
        "match": similarity >= 0.90,
    }
```

### 2c. Why Fuzzy Matching Matters

CrossRef may return a slightly different title than what Google Scholar reports. Common differences include punctuation changes, subtitle inclusion/exclusion, unicode vs ASCII characters, and capitalization. A Levenshtein ratio threshold of 0.90–0.95 catches legitimate matches while filtering false positives. You can tune this depending on how strict you want to be.

---

## Step 3: Orchestrate the Pipeline

### 3a. Full Pipeline Function

```python
import time
import random
from tqdm import tqdm


def scholar_to_doi(
    query: str,
    max_papers: int = 20,
    match_threshold: float = 0.90,
    delay_range: tuple = (1.5, 4.0),
    use_proxies: str = "free",
) -> list[dict]:
    """
    End-to-end pipeline: search Google Scholar → resolve DOIs via CrossRef.

    Returns a list of dicts, each containing Scholar metadata + DOI info.
    """
    # 1. Setup proxies
    setup_proxies(method=use_proxies)

    # 2. Search Google Scholar
    print(f"Searching Google Scholar for: '{query}'")
    papers = polite_search(query, max_results=max_papers, delay_range=delay_range)
    print(f"Found {len(papers)} papers.")

    # 3. Resolve DOIs
    enriched = []
    for paper in tqdm(papers, desc="Resolving DOIs"):
        bib = paper.get("bib", {})
        title = bib.get("title", "")
        authors = bib.get("author", [])
        year = bib.get("pub_year", "")

        doi_result = resolve_doi(
            title=title,
            authors=authors if isinstance(authors, list) else [authors],
            year=year,
            threshold=match_threshold,
        )

        enriched.append({
            "title": title,
            "authors": ", ".join(authors) if isinstance(authors, list) else authors,
            "year": year,
            "venue": bib.get("venue", ""),
            "num_citations": paper.get("num_citations", 0),
            "scholar_url": paper.get("pub_url", ""),
            "doi": doi_result["doi"] if doi_result and doi_result["match"] else None,
            "doi_url": f"https://doi.org/{doi_result['doi']}"
                       if doi_result and doi_result["match"] else None,
            "doi_match_score": doi_result["similarity_score"]
                               if doi_result else None,
            "doi_matched": doi_result["match"] if doi_result else False,
        })

        # Be polite to CrossRef too
        time.sleep(random.uniform(0.5, 1.5))

    return enriched
```

### 3b. Export Results

```python
import pandas as pd
import json


def export_results(results: list[dict], filename: str = "scholar_results"):
    """Export to both CSV and JSON."""
    df = pd.DataFrame(results)

    # CSV
    df.to_csv(f"{filename}.csv", index=False)
    print(f"Saved {len(results)} records to {filename}.csv")

    # JSON (pretty-printed)
    with open(f"{filename}.json", "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(results)} records to {filename}.json")

    # Summary
    matched = sum(1 for r in results if r["doi_matched"])
    print(f"\nDOI Resolution: {matched}/{len(results)} papers matched ({matched/len(results)*100:.1f}%)")

    return df
```

---

## Step 4: CLI Entry Point

```python
import argparse


def main():
    parser = argparse.ArgumentParser(
        description="Search Google Scholar and resolve DOIs via CrossRef"
    )
    parser.add_argument("query", help="Search query for Google Scholar")
    parser.add_argument("-n", "--max-papers", type=int, default=20,
                        help="Max papers to retrieve (default: 20)")
    parser.add_argument("-t", "--threshold", type=float, default=0.90,
                        help="Levenshtein match threshold (default: 0.90)")
    parser.add_argument("-o", "--output", default="scholar_results",
                        help="Output filename (without extension)")
    parser.add_argument("--proxy", choices=["free", "scraperapi", "luminati"],
                        default="free", help="Proxy method")

    args = parser.parse_args()

    results = scholar_to_doi(
        query=args.query,
        max_papers=args.max_papers,
        match_threshold=args.threshold,
        use_proxies=args.proxy,
    )

    export_results(results, filename=args.output)


if __name__ == "__main__":
    main()
```

### Usage Examples

```bash
# Basic search
python scholar_doi.py "transformer attention mechanism" -n 30

# Tight matching, custom output
python scholar_doi.py "CRISPR gene editing" -n 50 -t 0.95 -o crispr_papers

# With paid proxy
python scholar_doi.py "quantum computing error correction" --proxy scraperapi
```

---

## Step 5: Handling Edge Cases & Hardening

### 5a. Retry Logic

```python
from functools import wraps

def retry(max_attempts=3, backoff=2.0):
    """Decorator that retries a function with exponential backoff."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_attempts - 1:
                        raise
                    wait = backoff * (2 ** attempt) + random.uniform(0, 1)
                    print(f"  Retry {attempt+1}/{max_attempts} after {wait:.1f}s: {e}")
                    time.sleep(wait)
        return wrapper
    return decorator

# Apply to the DOI resolver
@retry(max_attempts=3, backoff=1.5)
def resolve_doi_with_retry(title, authors=None, year=None, threshold=0.90):
    return resolve_doi(title, authors, year, threshold)
```

### 5b. Papers Without DOIs

Not all papers have DOIs (preprints, theses, conference papers from smaller venues, older works). Expect a DOI resolution rate of roughly 60–85% depending on the field and publication era. The script handles this gracefully by marking `doi_matched: False` and still preserving all Scholar metadata.

### 5c. CrossRef "Polite Pool"

CrossRef provides faster, more reliable responses if you identify yourself via a `mailto:` parameter or User-Agent header. This is free — no API key required — and strongly recommended.

### 5d. Unicode & Title Normalization

```python
import unicodedata
import re

def normalize_title(title: str) -> str:
    """Normalize a title for comparison: lowercase, strip accents, remove punctuation."""
    title = unicodedata.normalize("NFKD", title)
    title = title.encode("ascii", "ignore").decode("ascii")
    title = re.sub(r"[^\w\s]", "", title)
    title = re.sub(r"\s+", " ", title).strip().lower()
    return title
```

---

## Project File Structure

```
scholar-doi-pipeline/
├── scholar_doi.py        # Main script (all-in-one)
├── requirements.txt      # Dependencies
├── README.md
├── config.py             # API keys, proxy settings (gitignored)
├── output/
│   ├── scholar_results.csv
│   └── scholar_results.json
└── tests/
    └── test_crossref.py  # Verify CrossRef matching logic
```

### requirements.txt

```
scholarly>=1.7
requests>=2.28
python-Levenshtein>=0.21
habanero>=1.2
pandas>=2.0
tqdm>=4.65
```

---

## Performance & Limitations

| Concern | Detail |
|---------|--------|
| **Google Scholar rate limits** | ~100 queries before CAPTCHA without proxies; use `FreeProxies()` or paid proxies |
| **CrossRef rate limits** | 50 req/sec in the polite pool (with `mailto:`); far more generous than Scholar |
| **DOI coverage** | ~60–85% of papers will resolve; varies by discipline |
| **Speed** | ~3–5 seconds per paper (Scholar delay + CrossRef lookup) |
| **Max results per query** | Google Scholar caps at ~1,000 results per query |
| **Cost** | $0 with free proxies; ~$29–49/mo with ScraperAPI for heavy use |

---

## Extension Ideas

- **Batch mode**: Read a list of paper titles from a CSV/text file and resolve DOIs in bulk (skip the Scholar search step entirely).
- **SerpAPI alternative**: Replace `scholarly` with SerpAPI's Google Scholar API for more reliable, structured results at the cost of an API key.
- **Caching**: Use SQLite or a simple JSON cache to avoid re-querying papers you've already resolved.
- **BibTeX export**: Use `scholarly.bibtex()` to generate BibTeX entries enriched with the resolved DOI.
- **Async version**: Use `aiohttp` + `asyncio` for concurrent CrossRef lookups (the bottleneck, not Scholar).
