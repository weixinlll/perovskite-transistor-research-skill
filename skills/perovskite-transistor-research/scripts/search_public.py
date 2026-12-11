"""Fetch public scholarly metadata from Crossref, OpenAlex, DOAJ and CiNii."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener

USER_AGENT = "PerovskiteResearchSkill/1.0 (public scholarly metadata)"
SUPPLEMENT_SUFFIX = re.compile(r"\.s\d+$", re.I)


def is_noise(record):
    doi = (record.get("doi") or "").lower()
    title = (record.get("title") or "").lower()
    return bool(SUPPLEMENT_SUFFIX.search(doi)) or any(
        phrase in title for phrase in ("supplementary material", "supporting information", "author response", "peer review")
    )


def fetch_json(url):
    headers = {"User-Agent": USER_AGENT}
    try:
        response = build_opener().open(Request(url, headers=headers), timeout=15)
    except URLError as error:
        if not isinstance(error.reason, OSError):
            raise
        response = build_opener(ProxyHandler({})).open(Request(url, headers=headers), timeout=15)
    with response:
        return json.load(response)


def crossref(query, limit):
    params = urlencode({
        "query.bibliographic": query,
        "rows": limit,
        "select": "DOI,title,published,container-title",
    })
    records = fetch_json(f"https://api.crossref.org/works?{params}")["message"]["items"]
    for record in records:
        yield {
            "doi": record["DOI"].lower(),
            "title": next(iter(record.get("title", [])), None),
            "year": record.get("published", {"date-parts": [[None]]})["date-parts"][0][0],
            "venue": next(iter(record.get("container-title", [])), None),
        }


def openalex(query, limit):
    params = urlencode({
        "search": query,
        "per_page": limit,
        "select": "doi,title,publication_year,primary_location",
    })
    records = fetch_json(f"https://api.openalex.org/works?{params}")["results"]
    for record in records:
        if record.get("doi"):
            source = (record.get("primary_location") or {}).get("source") or {}
            yield {
                "doi": record["doi"].lower().removeprefix("https://doi.org/"),
                "title": record.get("title"),
                "year": record.get("publication_year"),
                "venue": source.get("display_name"),
            }


def doaj(query, limit):
    params = urlencode({"pageSize": limit})
    records = fetch_json(f"https://doaj.org/api/search/articles/{quote(query, safe='')}?{params}")["results"]
    for record in records:
        metadata = record["bibjson"]
        doi = next((value["id"].lower() for value in metadata.get("identifier", []) if value["type"] == "doi"), None)
        yield {
            "doi": doi,
            "url": f"https://doaj.org/article/{record['id']}",
            "title": metadata.get("title"),
            "year": metadata.get("year"),
            "venue": (metadata.get("journal") or {}).get("title"),
        }


def cinii(query, limit):
    params = urlencode({"q": query, "format": "json", "count": limit})
    records = fetch_json(f"https://cir.nii.ac.jp/opensearch/all?{params}").get("items", [])
    for record in records:
        doi = next((value["@value"].lower() for value in record.get("dc:identifier", []) if value.get("@type") == "cir:DOI"), None)
        yield {
            "doi": doi,
            "url": record["@id"],
            "title": record.get("title"),
            "year": (record.get("prism:publicationDate") or "")[:4] or None,
            "venue": record.get("prism:publicationName"),
        }


def search(task):
    provider, query, limit = task
    try:
        return list(provider(query, limit)), None
    except (OSError, ValueError, KeyError) as error:
        return [], str(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", action="append", required=True, help="Topic phrase; repeat to add a query")
    parser.add_argument("--wide", action="store_true", help="Include DOAJ and CiNii Research")
    parser.add_argument("--limit", type=int, choices=range(1, 21), default=6, metavar="1-20")
    args = parser.parse_args()
    providers = (crossref, openalex, doaj, cinii) if args.wide else (crossref, openalex)
    tasks = [(provider, query, args.limit) for query in args.query for provider in providers]
    candidates = {}
    attempts = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (provider, query, _), (records, error) in zip(tasks, pool.map(search, tasks)):
            attempts.append({"source": provider.__name__, "query": query, "count": len(records), "error": error})
            for record in records:
                if is_noise(record):
                    continue
                doi = record.get("doi")
                url = f"https://doi.org/{doi}" if doi else record.get("url")
                if not url:
                    continue
                candidate = candidates.setdefault(doi or url, {**record, "url": url, "sources": []})
                if provider.__name__ not in candidate["sources"]:
                    candidate["sources"].append(provider.__name__)
    print(json.dumps({"attempts": attempts, "candidates": list(candidates.values())}, ensure_ascii=False, indent=2))
    return int(all(attempt["error"] is not None for attempt in attempts))


if __name__ == "__main__":
    raise SystemExit(main())
