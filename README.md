# tvtime2refract

Convert a [TV Time](https://www.tvtime.com/) GDPR data export into the refract export format.

## Usage

Request your data export from TV Time (GDPR request), unpack the CSVs, then:

```sh
python3 convert.py local/tvtime-gdpr-export local/output
```

Arguments are optional (defaults shown above). No dependencies beyond the Python 3 standard library.

This produces `tvtime-movies-<date>.json` and `tvtime-series-<date>.json` in the output directory.

## What gets converted

- **Movies** from `tracking-prod-records.csv`: watch state, watch date, rewatch count, release year.
- **Series** from `tracking-prod-records-v2.csv`: followed shows with watched episodes (season/episode numbers, TVDB episode ids, watch timestamps, rewatch counts). Favorites come from `user_tv_show_data.csv`.

## Known gaps

The GDPR export doesn't contain everything refract's format can hold. These fields are set to `null`:

- TVDB/IMDB ids for movies (the export has no movie ids at all)
- IMDB ids for series and episodes
- Episode names
- Series status (`continuing`, `up_to_date`, ...)
- Unwatched episodes — the GDPR data only records watched episodes, so series with no watches get empty `seasons` and `_noEpisodeData: true`
