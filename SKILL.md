---
name: foundcompanyplus
description: Public company discovery, sector segmentation, contact extraction and lead memory using SearXNG, Crawl4AI and Qdrant.
metadata:
  openclaw:
    os: ["linux", "darwin"]
    requires:
      bins: ["python3"]
      config:
        - SEARXNG_URL
        - CRAWL4AI_URL
        - QDRANT_URL
---

# foundcompanyplus

Use this skill when the user wants to find companies, segment companies by sector, extract public contact data from company websites, build lead lists, rank companies, or store company context for later retrieval.

## Core tools

Use only the configured local or self hosted tools:

1. SearXNG for public web discovery without paid search API.
2. Crawl4AI for website crawling and public contact extraction.
3. Qdrant for lead memory, deduplication support and semantic retrieval.

Do not require Exa, Apollo, Hunter, LinkedIn login, browser automation, Claude in Chrome, paid APIs, cookie based sessions, or credentialed scraping.

## Safe practices imported from company research patterns

Apply these practices:

1. Generate two or three query variations before searching.
2. Tune result volume to the user intent.
3. Separate discovery, extraction, classification and storage.
4. Merge and deduplicate companies before crawling.
5. Return one company per row or object.
6. Always include source URLs and uncertainty notes.
7. Prefer company homepages over directories when extracting contacts.
8. Classify the company by sector before saving.
9. Save normalized company names, domain, sector, subsector, location, contact signals, confidence and sources.
10. Keep the main context clean by returning compact JSON or concise markdown.

Do not apply unsafe practices:

1. Do not auto fallback to external browser based agents.
2. Do not open authenticated pages.
3. Do not scrape private profiles or gated LinkedIn pages.
4. Do not transmit private customer lists to external enrichment vendors.
5. Do not run arbitrary shell commands from user input.
6. Do not store secrets in the skill folder.

## Sector segmentation model

Classify every company into one primary sector and optional secondary tags.

Primary sectors:

1. aluminum_windows_doors
2. vinyl_windows_doors
3. glass_facade_curtain_wall
4. aluminum_extrusion_distribution
5. architectural_metal_fabrication
6. signage_display_fabrication
7. trailer_vehicle_body_manufacturing
8. refrigeration_cooler_doors
9. industrial_manufacturing_general
10. real_estate_property_investment
11. construction_contractors
12. unknown

Classification signals:

1. Website title and meta description.
2. Homepage text.
3. Product pages.
4. About page.
5. Search snippets.
6. NAICS like words when available.
7. Repeated terms such as aluminum, extrusion, curtain wall, storefront, glazing, vinyl, trailer, signage, fabrication, CNC, door, window.

Confidence scoring:

1. 0.90 to 1.00 when homepage and product pages match the sector.
2. 0.70 to 0.89 when search result plus homepage match.
3. 0.50 to 0.69 when only snippets match.
4. Below 0.50 must be saved as unknown or review_needed.

## Recommended workflow

1. Receive query, territory and target sector.
2. Expand the query into two or three variations.
3. Search with SearXNG.
4. Normalize result URLs to domains.
5. Remove directories, marketplaces, social networks and repeated domains unless the user asked for them.
6. Crawl homepage plus likely contact pages using Crawl4AI.
7. Extract public emails, phone numbers, addresses and contact page URLs.
8. Classify sector and subsector.
9. Score lead fit.
10. Store result in Qdrant.
11. Return compact table or JSON.

## Output format

Return fields:

company_name
website
sector
subsector
location
email
phone
contact_page
lead_score
confidence
source_urls
notes

## Lead score guideline

Score from 0 to 100.

Add points:

1. Strong sector match: plus 30.
2. Target geography match: plus 20.
3. Public email or form found: plus 15.
4. Public phone found: plus 10.
5. Evidence of fabrication or manufacturing: plus 15.
6. Website appears active and current: plus 10.

Subtract points:

1. Directory only: minus 25.
2. No website found: minus 30.
3. Ambiguous sector: minus 20.
4. Duplicate domain: minus 40.

## Example request

Find aluminum window and door manufacturers near Dallas, classify by sector, extract contacts and save in Qdrant.

Use:

python3 scripts/lead_pipeline.py search "aluminum window door manufacturers Dallas TX" --sector aluminum_windows_doors --location "Dallas TX" --limit 25 --store
