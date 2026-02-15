"""
Configuration Template for Scholar DOI Pipeline

Copy this file to config.py and fill in your API keys and preferences.
The config.py file is gitignored to prevent accidentally committing credentials.
"""

# ============================================================================
# PROXY CONFIGURATION
# ============================================================================

# Proxy method for Google Scholar requests
# Options:
#   - "free": Use free proxy rotation (unreliable, may be slow)
#   - "scraperapi": Use ScraperAPI service (paid, reliable)
#   - "luminati": Use Luminati/Bright Data proxies (paid, enterprise-grade)
#   - "none": No proxy (may get rate-limited quickly by Google Scholar)
PROXY_METHOD = "none"

# ScraperAPI Configuration
# Sign up at https://www.scraperapi.com/
# Used when PROXY_METHOD = "scraperapi"
SCRAPERAPI_KEY = ""

# Luminati/Bright Data Configuration
# Sign up at https://brightdata.com/
# Used when PROXY_METHOD = "luminati"
LUMINATI_USERNAME = ""
LUMINATI_PASSWORD = ""
LUMINATI_HOST = "zproxy.lum-superproxy.io"
LUMINATI_PORT = 22225

# ============================================================================
# CROSSREF CONFIGURATION
# ============================================================================

# Email for CrossRef API polite pool (faster rate limits)
# Provide your email to get better rate limits from CrossRef
# See: https://github.com/CrossRef/rest-api-doc#good-manners--more-reliable-service
CROSSREF_MAILTO = ""

# ============================================================================
# MATCHING CONFIGURATION
# ============================================================================

# Default Levenshtein similarity threshold for title matching
# Range: 0.0 to 1.0 (higher = stricter matching)
# Recommended: 0.85-0.95
DEFAULT_MATCH_THRESHOLD = 0.90

# ============================================================================
# RATE LIMITING CONFIGURATION
# ============================================================================

# Google Scholar request delays (seconds)
# Random delay between min and max to appear more human-like
# Recommended: 1.5-4.0 seconds to avoid getting blocked
SCHOLAR_DELAY_MIN = 1.5
SCHOLAR_DELAY_MAX = 4.0

# CrossRef request delays (seconds)
# CrossRef is more lenient, especially with polite pool
CROSSREF_DELAY_MIN = 0.5
CROSSREF_DELAY_MAX = 1.5
