#!/usr/bin/env python3
"""Convert a TV Time GDPR export to the refract export format.

Usage: python3 convert.py [gdpr_export_dir] [output_dir]

Produces tvtime-movies-<date>.json and tvtime-series-<date>.json.

Data not present in the GDPR export is set to null: TVDB/IMDB ids for
movies, IMDB ids for series/episodes, episode names, series status, and
unwatched episodes (only watched episodes appear in the GDPR data).
"""

import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path


def iso(ts):
    """'2021-12-25 11:41:01' -> '2021-12-25T11:41:01Z'"""
    return ts.replace(" ", "T") + "Z" if ts else None


def convert_movies(gdpr_dir):
    records = defaultdict(list)
    with open(gdpr_dir / "tracking-prod-records.csv", newline="") as f:
        for row in csv.DictReader(f):
            if row["entity_type"] == "movie":
                records[row["uuid"]].append(row)

    movies = []
    for uuid, rows in records.items():
        by_type = defaultdict(list)
        for r in rows:
            by_type[r["type"]].append(r)

        # skip leftover counter rows for movies no longer in the library
        if not (by_type.keys() & {"follow", "towatch", "watch"}):
            continue

        base = (by_type.get("follow") or by_type.get("towatch") or rows)[0]
        watches = sorted(r["created_at"] for r in by_type.get("watch", []))
        release = base.get("release_date") or ""

        movies.append({
            "id": {"tvdb": None, "imdb": None},
            "uuid": uuid,
            "created_at": iso(base["created_at"]),
            "title": base["movie_name"],
            "year": int(release[:4]) if release else None,
            "watched_at": iso(watches[0]) if watches else None,
            "is_watched": bool(watches),
            "is_favorite": False,
            "rewatch_count": max(int(r["rewatch_count"] or 0) for r in rows),
        })

    movies.sort(key=lambda m: m["uuid"], reverse=True)
    return movies


def convert_series(gdpr_dir):
    favorites = set()
    with open(gdpr_dir / "user_tv_show_data.csv", newline="") as f:
        for row in csv.DictReader(f):
            if row["is_favorited"] == "1":
                favorites.add(row["tv_show_id"])

    shows = {}       # series uuid -> show dict
    watches = defaultdict(dict)   # series uuid -> {episode_id: row}
    rewatches = defaultdict(int)  # episode_id -> rewatch count

    with open(gdpr_dir / "tracking-prod-records-v2.csv", newline="") as f:
        for row in csv.DictReader(f):
            key = row["key"]
            if key.startswith("user-series-"):
                shows[row["uuid"]] = row
            elif m := re.match(r"watch-episode-([0-9a-f-]{36})-", key):
                seen = watches[m.group(1)]
                ep_id = row["episode_id"]
                if ep_id not in seen or row["created_at"] < seen[ep_id]["created_at"]:
                    seen[ep_id] = row
            elif m := re.match(r"rewatch-episode-[0-9a-f-]{36}-[0-9a-f-]{36}-(\d+)", key):
                n = int(m.group(1))
                if n > rewatches[row["episode_id"]]:
                    rewatches[row["episode_id"]] = n

    # series with watches but no user-series record
    for uuid in watches:
        if uuid not in shows:
            shows[uuid] = next(iter(watches[uuid].values()))

    series = []
    for uuid, row in shows.items():
        seasons = defaultdict(list)
        for ep in watches[uuid].values():
            rewatch = rewatches[ep["episode_id"]]
            seasons[int(ep["season_number"])].append({
                "id": {"tvdb": int(ep["episode_id"]), "imdb": None},
                "number": int(ep["episode_number"]),
                "name": None,
                "special": ep.get("is_special") == "true",
                "is_watched": True,
                "watched_at": ep["created_at"],
                "rewatch_count": rewatch,
                "watched_count": 1 + rewatch,
            })

        series.append({
            "uuid": uuid,
            "id": {"tvdb": int(row["s_id"]), "imdb": None},
            "created_at": iso(row["created_at"]),
            "title": row["series_name"],
            "status": None,
            "is_favorite": row["s_id"] in favorites,
            "_noEpisodeData": not watches[uuid],
            "seasons": [
                {
                    "number": num,
                    "is_specials": num == 0,
                    "episodes": sorted(eps, key=lambda e: e["number"]),
                }
                for num, eps in sorted(seasons.items())
            ],
        })

    series.sort(key=lambda s: s["uuid"], reverse=True)
    return series


def main():
    gdpr_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "local/tvtime-gdpr-export")
    out_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "output")
    out_dir.mkdir(parents=True, exist_ok=True)

    today = date.today().isoformat()
    movies = convert_movies(gdpr_dir)
    series = convert_series(gdpr_dir)

    movies_path = out_dir / f"tvtime-movies-{today}.json"
    series_path = out_dir / f"tvtime-series-{today}.json"
    movies_path.write_text(json.dumps(movies, indent=2, ensure_ascii=False))
    series_path.write_text(json.dumps(series, indent=2, ensure_ascii=False))

    watched = sum(m["is_watched"] for m in movies)
    episodes = sum(len(se["episodes"]) for s in series for se in s["seasons"])
    print(f"{movies_path}: {len(movies)} movies ({watched} watched)")
    print(f"{series_path}: {len(series)} series ({episodes} watched episodes)")


if __name__ == "__main__":
    main()
