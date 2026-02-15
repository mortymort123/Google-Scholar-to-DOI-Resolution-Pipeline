# Google Scholar to DOI Resolution Pipeline

A Python package for searching Google Scholar and automatically resolving DOIs using the CrossRef API with intelligent fuzzy title matching.

## Overview

This tool automates the tedious process of finding DOIs for academic papers. It:

1. Searches Google Scholar for papers matching your query
2. Resolves DOIs for each paper using the CrossRef API
3. Uses fuzzy matching (Levenshtein distance) to handle title variations
4. Exports results to CSV and JSON formats with all metadata

## Features

- **Google Scholar Integration**: Scrapes paper metadata including titles, authors, citations, and abstracts
- **Proxy Support**: Built-in support for free proxies, ScraperAPI, and Luminati to avoid rate limiting
- **Intelligent DOI Resolution**: Uses CrossRef API with fuzzy title matching
- **Configurable Thresholds**: Adjust matching strictness to balance precision and recall
- **Progress Tracking**: Real-time progress bars and detailed logging
- **Multiple Export Formats**: Saves results as both CSV and JSON
- **Robust Error Handling**: Graceful degradation with automatic retries

## Installation

### Prerequisites

1. Python 3.8 or higher
2. Virtual environment support

On Debian/Ubuntu:
```bash
sudo apt install python3-venv
```

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd automated-research-project
```

2. Create and activate a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install the package in development mode:
```bash
pip install -e .
```

This installs all dependencies and makes the `scholar-doi-pipeline` command available.

## Configuration

### Basic Usage (No Configuration Required)

The pipeline works out of the box with default settings. However, for better performance, consider configuring:

### Optional: CrossRef Polite Pool

To get faster rate limits from CrossRef, provide your email:

```bash
cp scholar_doi_pipeline/config.example.py scholar_doi_pipeline/config.py
```

Edit `config.py` and set:
```python
CROSSREF_MAILTO = "your.email@example.com"
```

### Optional: Proxy Configuration

For large-scale scraping (>50 papers), proxies are recommended to avoid Google Scholar rate limiting.

**Option 1: Free Proxies (Unreliable)**
```python
PROXY_METHOD = "free"
```

**Option 2: ScraperAPI (Recommended)**
1. Sign up at https://www.scraperapi.com/
2. Set in config.py:
```python
PROXY_METHOD = "scraperapi"
SCRAPERAPI_KEY = "your_api_key_here"
```

**Option 3: Luminati/Bright Data (Enterprise)**
1. Sign up at https://brightdata.com/
2. Set in config.py:
```python
PROXY_METHOD = "luminati"
LUMINATI_USERNAME = "your_username"
LUMINATI_PASSWORD = "your_password"
```

## Usage

### Command Line Interface

**Basic search:**
```bash
scholar-doi-pipeline "transformer attention mechanism" -n 10
```

**Custom output filename:**
```bash
scholar-doi-pipeline "CRISPR gene editing" -n 20 -o crispr_papers
```

**Adjust matching threshold:**
```bash
# Stricter matching (fewer matches, higher confidence)
scholar-doi-pipeline "quantum computing" -n 15 -t 0.95

# Looser matching (more matches, lower confidence)
scholar-doi-pipeline "quantum computing" -n 15 -t 0.85
```

**Use proxies:**
```bash
scholar-doi-pipeline "neural networks" -n 50 --proxy scraperapi
```

**Verbose logging:**
```bash
scholar-doi-pipeline "machine learning" -n 10 -v
```

**All options:**
```
usage: scholar-doi-pipeline [-h] [-n MAX_PAPERS] [-t THRESHOLD] [-o OUTPUT]
                            [--proxy {none,free,scraperapi,luminati}] [-v]
                            [--output-dir OUTPUT_DIR]
                            query

positional arguments:
  query                 Search query for Google Scholar

optional arguments:
  -h, --help            show this help message and exit
  -n, --max-papers MAX_PAPERS
                        Maximum number of papers to fetch (default: 20)
  -t, --threshold THRESHOLD
                        Levenshtein similarity threshold (0.0-1.0, default: 0.90)
  -o, --output OUTPUT   Output filename without extension (default: scholar_results)
  --proxy {none,free,scraperapi,luminati}
                        Proxy method for Google Scholar (default: none)
  -v, --verbose         Enable verbose logging (DEBUG level)
  --output-dir OUTPUT_DIR
                        Output directory for results (default: output)
```

### Python API

You can also use the package programmatically:

```python
from scholar_doi_pipeline import scholar_to_doi, export_results, setup_logging

# Set up logging
setup_logging("INFO")

# Run the pipeline
results = scholar_to_doi(
    query="attention mechanism transformers",
    max_papers=10,
    match_threshold=0.90,
    use_proxies="none"
)

# Export results
df = export_results(results, filename="my_results", output_dir="output")

# Access individual results
for paper in results:
    if paper['doi_match']:
        print(f"{paper['title']}")
        print(f"  DOI: {paper['doi']}")
        print(f"  Match confidence: {paper['doi_similarity']:.2%}")
```

### Individual Components

```python
# Just resolve a DOI
from scholar_doi_pipeline import resolve_doi

result = resolve_doi(
    title="Attention Is All You Need",
    authors=["Vaswani"],
    threshold=0.90
)

if result and result['match']:
    print(f"DOI: {result['doi']}")

# Just search Google Scholar
from scholar_doi_pipeline import search_google_scholar, setup_proxies

setup_proxies("none")
papers = search_google_scholar("BERT", max_results=5)

for paper in papers:
    print(f"{paper['title']} ({paper['year']})")
```

## Output Format

### CSV Output

Columns:
- `title`: Paper title
- `authors`: Semicolon-separated list of authors
- `year`: Publication year
- `venue`: Publication venue (journal/conference)
- `abstract`: Paper abstract
- `url`: Google Scholar URL
- `eprint_url`: PDF/eprint URL (if available)
- `num_citations`: Citation count
- `doi`: Resolved DOI (or empty if not found)
- `doi_url`: Full DOI URL
- `doi_match`: Boolean indicating if DOI matched threshold
- `doi_similarity`: Levenshtein similarity score (0.0-1.0)
- `crossref_title`: Title from CrossRef (for verification)

### JSON Output

Same fields as CSV, but preserves data types (e.g., authors as list).

Example:
```json
[
  {
    "title": "Attention Is All You Need",
    "authors": ["Vaswani", "Shazeer", "Parmar", "..."],
    "year": "2017",
    "venue": "Advances in neural information processing systems",
    "doi": "10.48550/arXiv.1706.03762",
    "doi_url": "https://doi.org/10.48550/arXiv.1706.03762",
    "doi_match": true,
    "doi_similarity": 0.98,
    ...
  }
]
```

## How It Works

### Fuzzy Title Matching

The pipeline uses Levenshtein distance to match titles even when they differ slightly:

1. **Normalization**: Titles are normalized (lowercase, remove punctuation, strip accents)
2. **Comparison**: Normalized titles are compared using Levenshtein ratio (0.0-1.0)
3. **Thresholding**: Matches above the threshold are considered valid

Example:
```
Input:  "Attention Is All You Need!"
CrossRef: "Attention is all you need"
→ Normalized: "attention is all you need" (both)
→ Similarity: 1.0 ✓
```

### Rate Limiting

- **Google Scholar**: Random delays of 1.5-4.0 seconds between papers
- **CrossRef**: Delays of 0.5-1.5 seconds between requests
- **Polite Pool**: Use CROSSREF_MAILTO for 2x faster rate limits

### Error Handling

- Failed DOI resolutions don't stop the pipeline
- Automatic retry with exponential backoff for network errors
- All Scholar metadata is preserved even if CrossRef fails

## Performance

### Expected DOI Resolution Rates

- **Computer Science**: 70-85% (high arXiv coverage)
- **Life Sciences**: 75-90% (high DOI adoption)
- **Humanities**: 40-60% (lower DOI coverage)
- **Older papers**: Lower rates (DOIs weren't always used)

### Throughput

- **Without proxies**: ~10-15 papers/minute (may get rate-limited)
- **With free proxies**: ~5-10 papers/minute (slower but more reliable)
- **With paid proxies**: ~15-25 papers/minute (fastest and most reliable)

## Troubleshooting

### "Google Scholar blocked my IP"

**Solution**: Use proxies
```bash
scholar-doi-pipeline "query" -n 20 --proxy scraperapi
```

### "Low DOI match rate"

**Possible causes**:
1. Research field has low DOI adoption (check manually)
2. Threshold too strict (try `-t 0.85` instead of default 0.90)
3. Paper titles on Scholar don't match CrossRef exactly

**Debug**:
```bash
# Run with verbose logging to see similarity scores
scholar-doi-pipeline "query" -n 10 -v
```

### "CrossRef API is slow"

**Solution**: Add your email for polite pool (2x faster):
```python
# In config.py
CROSSREF_MAILTO = "your.email@example.com"
```

### "Import errors"

**Solution**: Make sure you installed in development mode:
```bash
pip install -e .
```

## Development

### Running Tests

```bash
# Unit tests only (fast, no API calls)
pytest tests/ -v

# Include integration tests (makes real API calls)
pytest tests/ -v --run-integration

# Run specific test file
pytest tests/test_utils.py -v
```

### Code Formatting

```bash
black scholar_doi_pipeline/
```

### Project Structure

```
scholar_doi_pipeline/
├── __init__.py              # Package API exports
├── utils.py                 # Text normalization, retry logic, logging
├── crossref_resolver.py     # CrossRef DOI resolution
├── scholar_search.py        # Google Scholar scraping with proxies
├── pipeline.py              # Orchestration and export
├── cli.py                   # Command-line interface
└── config.example.py        # Configuration template
```

## Citation

If you use this tool in your research, please cite:

```
[To be added]
```

## License

[To be determined]

## Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass: `pytest tests/ -v`
5. Format code: `black scholar_doi_pipeline/`
6. Submit a pull request

## Acknowledgments

- **CrossRef** for their excellent REST API and polite pool
- **scholarly** library for Google Scholar scraping capabilities
- **python-Levenshtein** for fast fuzzy string matching

## Roadmap

- [ ] Add support for other DOI sources (DataCite, etc.)
- [ ] Implement caching to avoid redundant API calls
- [ ] Add batch processing from CSV input
- [ ] Web interface for non-technical users
- [ ] Support for BibTeX export

## Support

For issues, questions, or feature requests, please open an issue on GitHub.
