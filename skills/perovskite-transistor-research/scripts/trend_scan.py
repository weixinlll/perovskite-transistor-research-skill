"""Count recent OpenAlex works by title search and group by year or primary topic."""

import argparse
import json
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

USER_AGENT = "PerovskiteResearchSkill/1.0 (public scholarly metadata)"


def fetch(params):
    url = "https://api.openalex.org/works?" + urlencode(params)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        response = build_opener().open(request, timeout=30)
    except OSError:
        response = build_opener(ProxyHandler({})).open(request, timeout=30)
    with response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", action="append", required=True, help="Title search phrase; repeat for multiple phrases")
    parser.add_argument("--from-year", type=int, default=2025)
    parser.add_argument("--to-year", type=int, default=2026)
    parser.add_argument("--group-by", choices=("publication_year", "primary_topic.id"), default="publication_year")
    args = parser.parse_args()
    result = {}
    for query in args.query:
        params = {
            "filter": f"title.search:{query},from_publication_date:{args.from_year}-01-01,to_publication_date:{args.to_year}-12-31",
            "group_by": args.group_by,
            "per-page": 50,
        }
        data = fetch(params)
        result[query] = {
            "count": data.get("meta", {}).get("count"),
            "groups": [
                {"name": group.get("key_display_name"), "count": group.get("count")}
                for group in data.get("group_by", [])
            ],
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
