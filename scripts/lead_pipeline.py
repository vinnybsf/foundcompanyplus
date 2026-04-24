#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse, urljoin

import requests
from dotenv import load_dotenv

load_dotenv()

SEARXNG_URL = os.getenv("SEARXNG_URL", "http://localhost:8080").rstrip("/")
CRAWL4AI_URL = os.getenv("CRAWL4AI_URL", "http://localhost:11235").rstrip("/")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "foundcompanyplus_leads")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))

BAD_DOMAINS = {
    "facebook.com", "linkedin.com", "instagram.com", "twitter.com", "x.com",
    "youtube.com", "yelp.com", "mapquest.com", "yellowpages.com", "bbb.org",
    "manta.com", "zoominfo.com", "apollo.io", "hunter.io", "crunchbase.com",
}

SECTOR_KEYWORDS = {
    "aluminum_windows_doors": ["aluminum window", "aluminium window", "aluminum door", "storefront", "commercial door", "thermal break", "fenestration"],
    "vinyl_windows_doors": ["vinyl window", "vinyl door", "replacement windows", "pvc window", "upvc"],
    "glass_facade_curtain_wall": ["curtain wall", "facade", "façade", "glazing", "glass wall", "architectural glass", "storefront glazing"],
    "aluminum_extrusion_distribution": ["aluminum extrusion", "extruded aluminum", "aluminum profiles", "aluminum distributor", "metal supply"],
    "architectural_metal_fabrication": ["architectural metal", "metal fabrication", "custom fabrication", "sheet metal", "aluminum fabrication"],
    "signage_display_fabrication": ["signage", "sign fabrication", "channel letters", "display fabrication", "acrylic signs", "neon"],
    "trailer_vehicle_body_manufacturing": ["trailer manufacturer", "horse trailer", "vehicle body", "truck body", "enclosed trailer"],
    "refrigeration_cooler_doors": ["cooler door", "refrigeration door", "walk in cooler", "display case", "commercial refrigeration"],
    "industrial_manufacturing_general": ["manufacturing", "fabrication", "cnc", "machining", "assembly"],
    "real_estate_property_investment": ["real estate", "property investment", "auction", "homes for sale", "land development"],
    "construction_contractors": ["contractor", "construction", "builder", "remodeling", "commercial construction"],
}

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+?1[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}")

@dataclass
class Lead:
    company_name: str
    website: str
    sector: str
    subsector: str
    location: str
    email: str
    phone: str
    contact_page: str
    lead_score: int
    confidence: float
    source_urls: List[str]
    notes: str


def request_json(method: str, url: str, **kwargs) -> Optional[Any]:
    try:
        response = requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        return {"error": str(exc), "url": url}


def normalize_domain(url: str) -> str:
    parsed = urlparse(url if url.startswith("http") else f"https://{url}")
    host = parsed.netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def clean_url(url: str) -> str:
    parsed = urlparse(url if url.startswith("http") else f"https://{url}")
    host = normalize_domain(url)
    return f"{parsed.scheme or 'https'}://{host}"


def is_bad_domain(domain: str) -> bool:
    return any(domain == bad or domain.endswith("." + bad) for bad in BAD_DOMAINS)


def build_query_variations(query: str, sector: str = "", location: str = "") -> List[str]:
    base = query.strip()
    variations = [base]
    if sector and sector in SECTOR_KEYWORDS:
        variations.append(f"{SECTOR_KEYWORDS[sector][0]} companies {location}".strip())
        variations.append(f"{SECTOR_KEYWORDS[sector][-1]} manufacturers {location}".strip())
    elif location:
        variations.append(f"{base} companies {location}")
        variations.append(f"{base} manufacturers {location}")
    return list(dict.fromkeys([v for v in variations if v]))[:3]


def searxng_search(query: str, limit: int) -> List[Dict[str, Any]]:
    url = f"{SEARXNG_URL}/search"
    params = {"q": query, "format": "json", "language": "en", "categories": "general"}
    data = request_json("GET", url, params=params)
    if not isinstance(data, dict) or "results" not in data:
        return []
    return data.get("results", [])[:limit]


def discover(query: str, sector: str, location: str, limit: int) -> List[Dict[str, Any]]:
    seen = set()
    rows = []
    per_query = max(5, min(limit, 30))
    for variation in build_query_variations(query, sector, location):
        for item in searxng_search(variation, per_query):
            url = item.get("url") or ""
            if not url:
                continue
            domain = normalize_domain(url)
            if not domain or domain in seen or is_bad_domain(domain):
                continue
            seen.add(domain)
            rows.append({
                "title": item.get("title", ""),
                "url": clean_url(url),
                "domain": domain,
                "snippet": item.get("content", ""),
                "source_query": variation,
            })
            if len(rows) >= limit:
                return rows
    return rows


def crawl_url(url: str) -> str:
    candidates = [
        ("POST", f"{CRAWL4AI_URL}/crawl", {"json": {"urls": [url]}}),
        ("POST", f"{CRAWL4AI_URL}/crawl", {"json": {"url": url}}),
        ("POST", f"{CRAWL4AI_URL}/run", {"json": {"url": url}}),
    ]
    for method, endpoint, kwargs in candidates:
        try:
            response = requests.request(method, endpoint, timeout=REQUEST_TIMEOUT, **kwargs)
            if response.status_code >= 400:
                continue
            text = response.text
            try:
                data = response.json()
                text = json.dumps(data, ensure_ascii=False)
            except Exception:
                pass
            if text:
                return text
        except Exception:
            continue
    return ""


def extract_contacts(text: str) -> Dict[str, str]:
    emails = sorted(set(e for e in EMAIL_RE.findall(text) if not e.lower().endswith((".png", ".jpg", ".jpeg"))))
    phones = sorted(set(PHONE_RE.findall(text)))
    return {
        "email": emails[0] if emails else "",
        "phone": phones[0] if phones else "",
    }


def find_contact_page(base_url: str, text: str) -> str:
    lower = text.lower()
    for path in ["/contact", "/contact-us", "/contacts", "/about", "/locations"]:
        if path.replace("/", "") in lower or path in lower:
            return urljoin(base_url, path)
    return urljoin(base_url, "/contact")


def classify_sector(text: str, requested_sector: str = "") -> Dict[str, Any]:
    low = text.lower()
    scores = {}
    for sector, keywords in SECTOR_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw.lower() in low)
        if requested_sector == sector:
            score += 1
        if score:
            scores[sector] = score
    if not scores:
        return {"sector": "unknown", "confidence": 0.30, "subsector": "review_needed"}
    sector = max(scores, key=scores.get)
    raw = scores[sector]
    confidence = min(0.95, 0.45 + raw * 0.12)
    return {"sector": sector, "confidence": round(confidence, 2), "subsector": "matched_keywords"}


def score_lead(classification: Dict[str, Any], location: str, text: str, contacts: Dict[str, str], duplicate: bool = False) -> int:
    score = 0
    if classification["sector"] != "unknown":
        score += 30
    if location and location.lower() in text.lower():
        score += 20
    if contacts.get("email"):
        score += 15
    if contacts.get("phone"):
        score += 10
    if any(w in text.lower() for w in ["fabrication", "manufacturing", "manufacturer", "cnc", "machining"]):
        score += 15
    if any(w in text.lower() for w in ["copyright 2025", "copyright 2026", "2025", "2026"]):
        score += 10
    if classification["sector"] == "unknown":
        score -= 20
    if duplicate:
        score -= 40
    return max(0, min(100, score))


def make_lead(result: Dict[str, Any], requested_sector: str, location: str) -> Lead:
    base_text = " ".join([result.get("title", ""), result.get("snippet", "")])
    crawled = crawl_url(result["url"])
    combined = f"{base_text}\n{crawled}"
    contacts = extract_contacts(combined)
    classification = classify_sector(combined, requested_sector)
    name = result.get("title") or result.get("domain")
    name = re.sub(r"\s*[|\-].*$", "", name).strip() or result.get("domain")
    return Lead(
        company_name=name,
        website=result["url"],
        sector=classification["sector"],
        subsector=classification["subsector"],
        location=location,
        email=contacts["email"],
        phone=contacts["phone"],
        contact_page=find_contact_page(result["url"], combined),
        lead_score=score_lead(classification, location, combined, contacts),
        confidence=classification["confidence"],
        source_urls=[result["url"]],
        notes="public web data only; verify before outreach" if classification["confidence"] >= 0.5 else "review needed; sector uncertain",
    )


def qdrant_upsert(leads: List[Lead]) -> Dict[str, Any]:
    create_payload = {
        "vectors": {"size": 8, "distance": "Cosine"}
    }
    requests.put(f"{QDRANT_URL}/collections/{QDRANT_COLLECTION}", json=create_payload, timeout=REQUEST_TIMEOUT)
    points = []
    for lead in leads:
        payload = asdict(lead)
        text = json.dumps(payload, ensure_ascii=False)
        digest = hashlib.sha256(text.encode()).digest()
        vector = [((digest[i] / 255.0) * 2) - 1 for i in range(8)]
        point_id = hashlib.sha256(lead.website.encode()).hexdigest()[:32]
        points.append({"id": point_id, "vector": vector, "payload": payload})
    res = requests.put(
        f"{QDRANT_URL}/collections/{QDRANT_COLLECTION}/points?wait=true",
        json={"points": points},
        timeout=REQUEST_TIMEOUT,
    )
    return {"status_code": res.status_code, "stored": len(points), "body": res.text[:500]}


def qdrant_query(text: str, limit: int) -> Dict[str, Any]:
    digest = hashlib.sha256(text.encode()).digest()
    vector = [((digest[i] / 255.0) * 2) - 1 for i in range(8)]
    payload = {"vector": vector, "limit": limit, "with_payload": True}
    data = request_json("POST", f"{QDRANT_URL}/collections/{QDRANT_COLLECTION}/points/search", json=payload)
    return data if isinstance(data, dict) else {"result": data}


def health() -> Dict[str, Any]:
    checks = {}
    for name, url in [("searxng", SEARXNG_URL), ("crawl4ai", CRAWL4AI_URL), ("qdrant", QDRANT_URL)]:
        try:
            r = requests.get(url, timeout=5)
            checks[name] = {"ok": r.status_code < 500, "status": r.status_code, "url": url}
        except Exception as exc:
            checks[name] = {"ok": False, "error": str(exc), "url": url}
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="foundcompanyplus lead discovery pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("health")

    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--sector", default="")
    s.add_argument("--location", default="")
    s.add_argument("--limit", type=int, default=20)
    s.add_argument("--store", action="store_true")

    q = sub.add_parser("query")
    q.add_argument("text")
    q.add_argument("--limit", type=int, default=10)

    args = parser.parse_args()

    if args.cmd == "health":
        print(json.dumps(health(), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "search":
        results = discover(args.query, args.sector, args.location, args.limit)
        leads = [make_lead(r, args.sector, args.location) for r in results]
        output = {"count": len(leads), "leads": [asdict(l) for l in leads]}
        if args.store and leads:
            output["qdrant"] = qdrant_upsert(leads)
        print(json.dumps(output, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "query":
        print(json.dumps(qdrant_query(args.text, args.limit), indent=2, ensure_ascii=False))
        return 0

    return 1

if __name__ == "__main__":
    sys.exit(main())
