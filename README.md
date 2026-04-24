# foundcompanyplus

OpenClaw skill for public company discovery, sector segmentation, contact extraction and lead memory.

It keeps the original stack:

1. SearXNG searches public web data without paid API.
2. Crawl4AI crawls websites and extracts public contacts.
3. Qdrant stores leads and context for later retrieval.

It adds safer best practices from company research workflows:

1. Query variations.
2. Dynamic result volume.
3. Company deduplication.
4. Sector classification.
5. Source tracking.
6. Confidence notes.
7. No browser fallback.
8. No paid enrichment API.
9. No credentialed scraping.

## Install in OpenClaw

```bash
mkdir -p ~/.openclaw/workspace/skills/foundcompanyplus
cp -R . ~/.openclaw/workspace/skills/foundcompanyplus/
openclaw gateway restart
openclaw skills list
```

## Environment

```bash
cp .env.example .env
```

Required:

```bash
SEARXNG_URL=http://searxng:8080
CRAWL4AI_URL=http://crawl4ai:11235
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=foundcompanyplus_leads
```

## Test

```bash
python3 scripts/lead_pipeline.py health
```

## Search and store leads

```bash
python3 scripts/lead_pipeline.py search "aluminum window manufacturers Dallas TX" --sector aluminum_windows_doors --location "Dallas TX" --limit 25 --store
```

## Query stored leads

```bash
python3 scripts/lead_pipeline.py query "curtain wall fabricators near Dallas" --limit 10
```
