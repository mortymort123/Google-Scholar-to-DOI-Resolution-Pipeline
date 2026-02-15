#!/usr/bin/env python3
"""
Example usage of the Scholar DOI Pipeline (Phases 1-3)

This script demonstrates the CrossRef DOI resolution functionality.
Note: Requires dependencies to be installed (pip install -r requirements.txt)
"""

from scholar_doi_pipeline.crossref_resolver import resolve_doi
from scholar_doi_pipeline.utils import setup_logging, normalize_title


def main():
    # Set up logging to see what's happening
    logger = setup_logging("INFO")

    print("=" * 70)
    print("Scholar DOI Pipeline - CrossRef Resolution Demo")
    print("=" * 70)

    # Example 1: Famous paper with author
    print("\n[Example 1] Resolving DOI with author information:")
    print("-" * 70)

    result = resolve_doi(
        title="Attention Is All You Need",
        authors=["Vaswani", "Shazeer", "Parmar"],
        year="2017"
    )

    if result and result['match']:
        print(f"✓ Match found!")
        print(f"  Input title: Attention Is All You Need")
        print(f"  CrossRef title: {result['crossref_title']}")
        print(f"  DOI: {result['doi']}")
        print(f"  DOI URL: {result['doi_url']}")
        print(f"  Similarity score: {result['similarity_score']:.3f}")
        print(f"  CrossRef score: {result['crossref_score']}")
    else:
        print("✗ No match found or similarity below threshold")

    # Example 2: Paper with slight title variation
    print("\n[Example 2] Resolving DOI with title variation:")
    print("-" * 70)

    result = resolve_doi(
        title="BERT: Pre-training of Deep Bidirectional Transformers",
        authors=["Devlin"]
    )

    if result and result['match']:
        print(f"✓ Match found!")
        print(f"  Input title: BERT: Pre-training of Deep Bidirectional Transformers")
        print(f"  CrossRef title: {result['crossref_title']}")
        print(f"  DOI: {result['doi']}")
        print(f"  Similarity score: {result['similarity_score']:.3f}")
    else:
        print("✗ No match found or similarity below threshold")

    # Example 3: Title normalization demo
    print("\n[Example 3] Title normalization demonstration:")
    print("-" * 70)

    titles = [
        "Attention Is All You Need!",
        "BERT: Pre-training of Deep Bidirectional Transformers",
        "Deep Residual Learning for Image Recognition",
        "Generative Adversarial Networks (GANs)"
    ]

    for title in titles:
        normalized = normalize_title(title)
        print(f"  Original:   {title}")
        print(f"  Normalized: {normalized}")
        print()

    print("=" * 70)
    print("Demo complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()
