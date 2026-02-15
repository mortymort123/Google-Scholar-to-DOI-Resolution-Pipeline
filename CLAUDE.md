# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is the **Google Scholar to DOI Resolution Pipeline** - a Python package that automates the process of searching Google Scholar for academic papers and resolving their DOIs using the CrossRef API with intelligent fuzzy title matching.

## Development Commands

### Setup
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install in development mode
pip install -e .
```

### Running the CLI
```bash
# Basic usage
python -m scholar_doi_pipeline.cli "search query" -n 10

# Or use the installed command
scholar-doi-pipeline "search query" -n 10

# With options
scholar-doi-pipeline "query" -n 20 -t 0.85 -o output_name --proxy none -v
```

### Testing
```bash
# Run unit tests only (fast, no API calls)
pytest tests/ -v

# Run all tests including integration tests (makes real API calls)
pytest tests/ -v --run-integration

# Run specific test file
pytest tests/test_utils.py -v
pytest tests/test_crossref.py -v

# Run with coverage
pytest tests/ --cov=scholar_doi_pipeline --cov-report=html
```

### Code Formatting
```bash
# Format all code
black scholar_doi_pipeline/

# Check formatting without changes
black --check scholar_doi_pipeline/
```

## Architecture

### Module Structure

```
scholar_doi_pipeline/
├── __init__.py              # Package initialization and API exports
├── utils.py                 # Core utilities (normalization, retry, logging)
├── crossref_resolver.py     # CrossRef API integration
├── scholar_search.py        # Google Scholar scraping with proxy support
├── pipeline.py              # Main orchestration and export logic
├── cli.py                   # Command-line interface
└── config.example.py        # Configuration template (copy to config.py)
```

### Data Flow

```
User Query
    ↓
[scholar_search.py] → Search Google Scholar → Paper Metadata
    ↓
[pipeline.py] → Orchestration
    ↓
[crossref_resolver.py] → Resolve DOIs → DOI + Similarity Score
    ↓
[pipeline.py] → Combine Results → Export CSV/JSON
    ↓
Output Files (output/)
```

### Key Components

**1. utils.py** - Foundation utilities
- `normalize_title()`: Text normalization for fuzzy matching (Unicode, punctuation removal)
- `@retry` decorator: Exponential backoff for API calls
- `setup_logging()`: Logging configuration

**2. crossref_resolver.py** - DOI resolution
- `resolve_doi()`: Query CrossRef API and match using Levenshtein distance
- Returns DOI, similarity score, match status
- Supports polite pool for better rate limits

**3. scholar_search.py** - Google Scholar integration
- `setup_proxies()`: Configure proxy method (free/scraperapi/luminati/none)
- `search_google_scholar()`: Scrape papers with progress bars and delays
- `extract_metadata()`: Parse scholarly paper objects

**4. pipeline.py** - Main orchestration
- `scholar_to_doi()`: Run full pipeline (Scholar → DOI resolution)
- `export_results()`: Export to CSV and JSON with summary stats
- Combines all components

**5. cli.py** - User interface
- Argument parsing with argparse
- User-friendly error messages
- Progress reporting

### Configuration Priority

1. Environment variables (`.env` file)
2. `config.py` file (gitignored)
3. Default values in code

### Testing Strategy

**Unit Tests** (`test_utils.py`, `test_crossref.py`)
- Mock external API calls
- Test individual functions in isolation
- Fast execution, no network dependencies

**Integration Tests** (`test_integration.py`)
- Real API calls to CrossRef (and optionally Scholar)
- Marked with `@pytest.mark.integration`
- Skipped by default, run with `--run-integration`
- Verify end-to-end functionality

### Error Handling Philosophy

- **Graceful degradation**: Failed DOI resolutions don't stop the pipeline
- **Retry logic**: Automatic retry with exponential backoff for transient errors
- **Preserve data**: All Scholar metadata is kept even if CrossRef fails
- **User-friendly**: CLI provides clear error messages and suggestions

### Rate Limiting

- **Google Scholar**: 1.5-4.0 second delays (configurable, randomized)
- **CrossRef**: 0.5-1.5 second delays (faster with polite pool)
- **Proxies**: Essential for >50 papers to avoid IP blocking

### Fuzzy Matching Details

1. **Normalization** (`utils.normalize_title`):
   - Unicode NFKD normalization
   - Accent removal
   - Lowercase conversion
   - Punctuation removal
   - Whitespace normalization

2. **Comparison** (`crossref_resolver.resolve_doi`):
   - Levenshtein ratio (0.0 to 1.0)
   - Default threshold: 0.90 (90% similarity)
   - Configurable per query

3. **Best Match Selection**:
   - Fetch top 3 CrossRef results
   - Compare each with normalized input title
   - Select highest Levenshtein score
   - Return only if above threshold

## Important Notes for Development

### When Modifying the Code

1. **Always run tests** after changes:
   ```bash
   pytest tests/ -v
   ```

2. **Format code** before committing:
   ```bash
   black scholar_doi_pipeline/
   ```

3. **Update tests** if adding new functionality

4. **Update CLAUDE.md and README.md** if changing architecture

### Common Development Tasks

**Add a new configuration option:**
1. Add to `config.example.py` with comments
2. Add to `.env.example`
3. Update README.md configuration section
4. Update default in code (for fallback)

**Add a new proxy provider:**
1. Update `scholar_search.setup_proxies()`
2. Add credentials to `config.example.py`
3. Update CLI `--proxy` choices
4. Update README.md

**Change matching algorithm:**
1. Modify `crossref_resolver.resolve_doi()`
2. Update tests in `test_crossref.py`
3. Document in README.md "How It Works" section

### Debugging Tips

**Enable verbose logging:**
```bash
scholar-doi-pipeline "query" -n 5 -v
```

**Check individual components:**
```python
from scholar_doi_pipeline import resolve_doi, setup_logging

setup_logging("DEBUG")
result = resolve_doi("Test Paper Title")
print(result)
```

**Test CrossRef without Scholar:**
```python
from scholar_doi_pipeline import resolve_doi
result = resolve_doi("Attention Is All You Need", authors=["Vaswani"])
```

### Known Limitations

1. **Google Scholar rate limiting**: May block IP after ~100-200 requests without proxies
2. **CrossRef coverage**: Not all papers have DOIs (especially older or non-journal papers)
3. **Title variations**: Fuzzy matching helps but isn't perfect
4. **Proxy reliability**: Free proxies are slow and unreliable

## Dependencies

### Production
- `scholarly`: Google Scholar scraping
- `requests`: HTTP requests for CrossRef API
- `python-Levenshtein`: Fast fuzzy string matching
- `pandas`: Data manipulation and CSV export
- `tqdm`: Progress bars

### Development
- `pytest`: Testing framework
- `pytest-mock`: Mocking for unit tests
- `black`: Code formatting
