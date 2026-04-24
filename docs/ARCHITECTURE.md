# Architecture

foundcompanyplus uses a four stage pipeline.

1. Discovery

SearXNG receives two or three query variations and returns public results.

2. Normalization

URLs are normalized to domains. Directories, social networks and duplicate domains are filtered unless explicitly requested.

3. Extraction

Crawl4AI crawls homepage and likely contact pages. The fallback extractor parses emails, phones, addresses and contact page URLs from returned text or HTML.

4. Memory

Qdrant stores normalized lead records with sector, score, confidence, source URLs and notes.

# Safety boundaries

No paid API is required.
No external browser fallback is used.
No login based scraping is used.
No secrets are stored in the repository.
