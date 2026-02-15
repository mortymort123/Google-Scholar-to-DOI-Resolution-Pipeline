# Implementation Plan: Google Scholar → DOI Pipeline

## Overview

Implement a Python application that searches Google Scholar for academic papers and resolves DOIs via the CrossRef REST API. The implementation will use a modular architecture for better testability and maintainability.

## File Structure

```
automated-research-project/
├── scholar_doi_pipeline/
│   ├── __init__.py
│   ├── utils.py               # Retry logic, title normalization, logging
│   ├── crossref_resolver.py   # DOI resolution via CrossRef API
│   ├── scholar_search.py      # Google Scholar scraping with proxies
│   ├── pipeline.py            # Orchestration (search → resolve → export)
│   ├── cli.py                 # Main CLI entry point
│   ├── config.example.py      # Configuration template
│   └── config.py              # User config (gitignored)
├── tests/
│   ├── __init__.py
│   ├── test_utils.py
│   ├── test_crossref.py
│   └── test_integration.py
├── output/                    # Generated CSV/JSON (gitignored)
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
├── .env.example
├── README.md
└── setup.py                   # Make package installable
```

## Implementation Order

### Phase 1: Foundation

**1. Create .gitignore**
- Ignore: config.py, output/, __pycache__/, *.pyc, .pytest_cache/, venv/, .env

**2. Create requirements.txt**
```
scholarly>=1.7
requests>=2.28
python-Levenshtein>=0.21
pandas>=2.0
tqdm>=4.65
```

**3. Create requirements-dev.txt**
```
pytest>=7.4
pytest-mock>=3.11
black>=23.0
```

**4. Create directory structure**
- scholar_doi_pipeline/ with __init__.py
- tests/ with __init__.py
- output/

**5. Create config.example.py**
- PROXY_METHOD options: "free", "scraperapi", "luminati"
- SCRAPERAPI_KEY, LUMINATI_* credentials
- CROSSREF_MAILTO for polite pool
- Default thresholds and delays

**6. Create .env.example**
- Same variables as config.example.py in environment format

### Phase 2: Core Utilities

**7. Implement utils.py**

Functions:
- `normalize_title(title: str) -> str`
  - Unicode normalization (NFKD)
  - Remove accents, punctuation
  - Lowercase and strip whitespace
  - Used for fuzzy matching

- `retry(max_attempts=3, backoff=2.0)` decorator
  - Exponential backoff: wait = backoff * (2 ** attempt) + random(0,1)
  - Reraise on final attempt
  - Log retry attempts

- `setup_logging(level="INFO")`
  - Console handler with formatting
  - Optional file handler

### Phase 3: CrossRef Integration

**8. Implement crossref_resolver.py**

Constants:
- `CROSSREF_API = "https://api.crossref.org/works"`
- `CROSSREF_HEADERS` with User-Agent and mailto

Functions:
- `resolve_doi(title: str, authors: list[str] = None, year: str = None, threshold: float = 0.90) -> dict | None`
  - Query CrossRef with `query.bibliographic` param
  - Optional `query.author` param (first author's last name)
  - Fetch top 3 results
  - Calculate Levenshtein ratio between titles
  - Return dict with: doi, crossref_title, similarity_score, match (bool), crossref_score
  - Apply @retry decorator
  - Return None on failure

### Phase 4: Google Scholar Integration

**9. Implement scholar_search.py**

Functions:
- `setup_proxies(method: str = "free") -> None`
  - Load config from config.py or environment variables
  - Initialize ProxyGenerator from scholarly
  - Configure: FreeProxies(), ScraperAPI(), or Luminati()
  - Call scholarly.use_proxy(pg)

- `extract_metadata(paper: dict) -> dict`
  - Parse scholarly paper object
  - Extract: title, authors, year, venue, abstract, url, eprint_url, num_citations
  - Return clean dict

- `search_google_scholar(query: str, max_results: int = 10, delay_range: tuple = (1.5, 4.0)) -> list[dict]`
  - Call scholarly.search_pubs(query)
  - Iterate with tqdm progress bar
  - Add random delay between papers: time.sleep(random.uniform(*delay_range))
  - Return list of metadata dicts

### Phase 5: Pipeline Orchestration

**10. Implement pipeline.py**

Functions:
- `scholar_to_doi(query: str, max_papers: int = 20, match_threshold: float = 0.90, delay_range: tuple = (1.5, 4.0), use_proxies: str = "free") -> list[dict]`
  - Setup proxies
  - Search Google Scholar
  - For each paper: resolve DOI with CrossRef
  - Add CrossRef delay: time.sleep(random.uniform(0.5, 1.5))
  - Build enriched dict with Scholar metadata + DOI info
  - Return list of enriched papers

- `export_results(results: list[dict], filename: str = "scholar_results") -> pd.DataFrame`
  - Create pandas DataFrame
  - Export to CSV: df.to_csv(f"{filename}.csv", index=False)
  - Export to JSON: json.dump() with indent=2, ensure_ascii=False
  - Print summary stats: X/Y papers matched (percentage)
  - Return DataFrame

### Phase 6: CLI Interface

**11. Implement cli.py**

- `main()` function with argparse
  - Arguments:
    - `query` (required): Search query
    - `-n, --max-papers`: Max papers (default: 20)
    - `-t, --threshold`: Levenshtein threshold (default: 0.90)
    - `-o, --output`: Output filename without extension (default: "scholar_results")
    - `--proxy`: Proxy method choice (default: "free")
  - Create output/ directory if not exists
  - Call scholar_to_doi()
  - Call export_results() with path to output/
  - Handle exceptions and print user-friendly errors

- `if __name__ == "__main__":` block

### Phase 7: Package Setup

**12. Create setup.py**
- Package name: scholar-doi-pipeline
- Install requires from requirements.txt
- Entry point: console_scripts pointing to cli.main()
- Allows: `pip install -e .` and `scholar-doi-pipeline` command

**13. Update __init__.py files**
- scholar_doi_pipeline/__init__.py: Import main functions for API usage
- tests/__init__.py: Empty

### Phase 8: Testing

**14. Implement test_utils.py**
- Test normalize_title() with Unicode, punctuation, whitespace
- Test retry decorator with mock failures

**15. Implement test_crossref.py**
- Mock requests.get() to return sample CrossRef responses
- Test resolve_doi() with exact match (score=1.0)
- Test resolve_doi() with fuzzy match (score=0.92)
- Test resolve_doi() with no match (score=0.5)
- Test resolve_doi() with API failure

**16. Implement test_integration.py**
- Test with known paper: "Attention Is All You Need"
- Should resolve DOI: 10.48550/arXiv.1706.03762 or similar
- Use real API (not mocked) but skip if rate limited
- Pytest marker: @pytest.mark.integration

### Phase 9: Documentation

**17. Create README.md**

Sections:
- Overview
- Installation (pip install -r requirements.txt)
- Configuration (copy config.example.py to config.py, set API keys)
- Usage (command examples)
- Output format (CSV/JSON structure)
- Proxy options (free vs paid)
- Troubleshooting (rate limits, low match rates)

**18. Update CLAUDE.md**

Add:
- Development commands: pytest, pip install -e ., python -m scholar_doi_pipeline.cli
- Architecture: Modular structure, Scholar scraping → CrossRef resolution pipeline
- Key files and their purposes
- Testing approach
- Note about proxy configuration in config.py

## Critical Files to Modify/Create

1. `.gitignore` - Prevent committing sensitive config and output
2. `scholar_doi_pipeline/utils.py` - Foundation for other modules
3. `scholar_doi_pipeline/crossref_resolver.py` - Core DOI resolution
4. `scholar_doi_pipeline/scholar_search.py` - Google Scholar integration
5. `scholar_doi_pipeline/pipeline.py` - Orchestration logic
6. `scholar_doi_pipeline/cli.py` - User-facing interface
7. `requirements.txt` - Dependency specification

## Key Technical Details

**Error Handling Strategy**
- Graceful degradation: failed DOI resolutions don't stop the pipeline
- Retry with exponential backoff for network errors
- Preserve all Scholar metadata even if CrossRef fails
- Log warnings for low similarity scores

**Rate Limiting**
- Google Scholar: Random delays between papers (1.5-4.0s default)
- CrossRef: Smaller delays (0.5-1.5s), relies on polite pool
- Proxies: Essential for more than ~100 papers

**Fuzzy Matching**
- Levenshtein ratio (0.0 to 1.0 scale)
- Default threshold: 0.90 (90% similarity)
- Catches legitimate matches despite minor title differences
- Configurable via CLI flag

**Configuration Priority**
1. Environment variables (e.g., SCRAPERAPI_KEY)
2. config.py file
3. Defaults in code

## Verification Steps

### Unit Tests
```bash
pytest tests/test_utils.py -v
pytest tests/test_crossref.py -v
```

### Integration Test
```bash
pytest tests/test_integration.py -v --run-integration
```

### Manual End-to-End Test
```bash
# Install in development mode
pip install -e .

# Test with a simple query
python -m scholar_doi_pipeline.cli "transformer attention" -n 5 -o test_output

# Verify output files
ls output/
cat output/test_output.csv
cat output/test_output.json

# Check success rate
# Should see message like "DOI Resolution: X/5 papers matched (XX%)"
```

### Test Different Proxies
```bash
# Free proxies (may be slow/unreliable)
python -m scholar_doi_pipeline.cli "CRISPR" -n 3 --proxy free

# ScraperAPI (requires API key in config.py)
python -m scholar_doi_pipeline.cli "CRISPR" -n 3 --proxy scraperapi
```

### Verify Fuzzy Matching
```bash
# Use tight threshold - should match fewer papers
python -m scholar_doi_pipeline.cli "quantum computing" -n 10 -t 0.95

# Use loose threshold - should match more papers
python -m scholar_doi_pipeline.cli "quantum computing" -n 10 -t 0.85

# Compare the match rates
```

## Success Criteria

- [ ] All unit tests pass
- [ ] Integration test successfully resolves DOI for "Attention Is All You Need"
- [ ] CLI runs without errors and produces CSV + JSON output
- [ ] Output contains expected fields: title, authors, year, doi, doi_url, doi_match_score
- [ ] DOI resolution rate is 60-85% for typical queries
- [ ] README includes complete installation and usage instructions
- [ ] CLAUDE.md updated with development commands and architecture
