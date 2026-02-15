"""
Command Line Interface for Scholar DOI Pipeline

Provides a user-friendly CLI for searching Google Scholar and resolving DOIs.
"""

import argparse
import sys
import logging

from .pipeline import scholar_to_doi, export_results
from .utils import setup_logging


def main():
    """
    Main CLI entry point.

    Parses command line arguments and runs the Scholar → DOI pipeline.
    """
    parser = argparse.ArgumentParser(
        description="Search Google Scholar and resolve DOIs using CrossRef API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Search for 5 papers about transformers
  %(prog)s "transformer attention mechanism" -n 5

  # Search with custom threshold and output filename
  %(prog)s "CRISPR gene editing" -n 10 -t 0.95 -o crispr_papers

  # Use ScraperAPI proxy (requires API key in config.py)
  %(prog)s "quantum computing" -n 20 --proxy scraperapi

  # Verbose logging
  %(prog)s "neural networks" -n 5 -v
        """
    )

    # Required arguments
    parser.add_argument(
        "query",
        type=str,
        help="Search query for Google Scholar"
    )

    # Optional arguments
    parser.add_argument(
        "-n", "--max-papers",
        type=int,
        default=20,
        help="Maximum number of papers to fetch (default: 20)"
    )

    parser.add_argument(
        "-t", "--threshold",
        type=float,
        default=0.90,
        help="Levenshtein similarity threshold for DOI matching (0.0-1.0, default: 0.90)"
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        default="scholar_results",
        help="Output filename without extension (default: scholar_results)"
    )

    parser.add_argument(
        "--proxy",
        type=str,
        choices=["none", "free", "scraperapi", "luminati"],
        default="none",
        help="Proxy method for Google Scholar (default: none)"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging (DEBUG level)"
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Output directory for results (default: output)"
    )

    # Parse arguments
    args = parser.parse_args()

    # Set up logging
    log_level = "DEBUG" if args.verbose else "INFO"
    setup_logging(log_level)
    logger = logging.getLogger("scholar_doi_pipeline")

    # Validate threshold
    if not 0.0 <= args.threshold <= 1.0:
        logger.error("Threshold must be between 0.0 and 1.0")
        sys.exit(1)

    # Print welcome banner
    print("\n" + "=" * 70)
    print("Scholar DOI Pipeline")
    print("=" * 70)

    try:
        # Run the pipeline
        results = scholar_to_doi(
            query=args.query,
            max_papers=args.max_papers,
            match_threshold=args.threshold,
            use_proxies=args.proxy
        )

        if not results:
            logger.warning("No results to export. Exiting.")
            sys.exit(0)

        # Export results
        logger.info(f"\nExporting results to {args.output_dir}/...")
        df = export_results(
            results=results,
            filename=args.output,
            output_dir=args.output_dir
        )

        print("\n" + "=" * 70)
        print("✓ Pipeline completed successfully!")
        print(f"✓ Results saved to:")
        print(f"  - {args.output_dir}/{args.output}.csv")
        print(f"  - {args.output_dir}/{args.output}.json")
        print("=" * 70 + "\n")

    except KeyboardInterrupt:
        logger.warning("\nPipeline interrupted by user")
        sys.exit(130)

    except Exception as e:
        logger.error(f"\nPipeline failed with error: {str(e)}", exc_info=args.verbose)
        print("\n" + "=" * 70)
        print("✗ Pipeline failed!")
        print(f"✗ Error: {str(e)}")
        if not args.verbose:
            print("✗ Run with -v flag for detailed error information")
        print("=" * 70 + "\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
