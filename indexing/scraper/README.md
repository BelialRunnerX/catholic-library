# Benedict's Catholic Library: public bibliographic index ingester

This Python 3 stdlib tool extracts title, attribution/author, edition or collection, period/date label where supplied, conservative topic tags, and direct outbound resource URLs from curated *public indexes*. It does not collect work text, accounts, personal data, cookies, API credentials, or site visitors' information. No sign-in, paid resource, website bypass, or content mirroring. It is intended for periodic catalogue review, not high-volume traversal of the web.

## Run

From this directory:

```sh
python -m unittest -v test_ingest.py
python ingest.py --base ../../bcl-github-pages/docs/catalog.json --output output --verify-limit 8
python validate_output.py --base ../../bcl-github-pages/docs/catalog.json
# Optional if the base changes while a crawl is running:
python review_output.py --base ../../bcl-github-pages/docs/catalog.json
python validate_output.py --base ../../bcl-github-pages/docs/catalog.json
```

The default base path is the portable catalogue when present, otherwise the prior Sites worker catalogue. Use the most recent base, and merge only after validation. Repeat runs produce identical IDs for the same canonical host/path regardless of order. IDs do not replace current catalogue IDs. Set `--verify-limit 0` for an index-only inventory; use a larger limit (up to 250) for paced, bounded destination verification. Do not run overlapping instances on the same hosts. Run times depend on robots rules and network latency.

## Sources and source semantics

- **New Advent Fathers**: work links underneath publisher author headings, dates of authors (if displayed), historical collections and source classifications. Local councils and historical liturgies are not labelled as ecumenical doctrine. Entries in apocryphal or disputed/spurious groups go to review.
- **CCEL Fathers**: numbered volumes of Ante-Nicene and Nicene/Post-Nicene Fathers, the collections' historical editorial roles and bibliographic headings. Collections may contain works already indexed individually. The volume is a distinct edition/container rather than an extra record for the same individual work.
- **Tertullian Project**: narrowly recognizes historical English translation links near headings; files are held for editorial review, because the website has varied structure and headings alone may not reliably identify each work or author. If robots is unavailable, no index request is made.
- **Early Christian Writings**: dates from its historical research index are labeled publisher estimates. Recognized author discovery pages may be eligible as reference archives; other dated entries are retained for review because the site's scope includes apocrypha, disputed material, and noncanonical documents. Never describe this site as official Catholic doctrine.

Published subjects are conservative suggestions from titles and collections, not theological endorsements or full-text topic analysis. `year` is intentionally null for ancient work dates that the index does not establish. Author dates and date ranges are separate metadata. For historical or contested material, users should consult scholarly editions and Catholic teaching.

## Output (JSON)

- `index-confirmed.json`: unique eligible records with a real link in a successfully fetched publisher index. These are not all destination-verified; check `metadata_verification` for each row.
- `destination-verified.json`: strict subset checked against the destination itself, HTTP 200 plus a readable non-error HTML title, using only an initial bounded HTML sample. This does not certify translation accuracy or authenticity.
- `review-candidates.json`: questionable attribution, canon status, technical destination failures, or insufficient metadata. Do **not** silently merge these into authoritative Catholic collections.
- `duplicate-log.json`: canonical URL, stable ID, or normalized title/author duplicates against the base and current run.
- `transport-log.json`: URLs, status, byte counts, errors, robots decisions. No page bodies or cookies saved.
- `report.json`: source counts, review counts, destination attempts and failures. 

Review provenance (live index URL, edition, source group, date labels, metadata verification state) on each record. Preserve these fields when merging; if the application does not surface them, add a source/verification detail view or restrict publication to a strict subset until that is done. Do not report “all links verified” based only on publisher index links.

## Crawler safeguards

- Identifiable User-Agent; requests are read-only and explicitly configured.
- Same-host rate limits use the larger of a minimum pacing interval, applicable robots crawl-delay, and applicable robots request rate. No parallel requests inside the ingester.
- Robots checked before requests; 404 means no robots file, other errors or unavailable/malformed rules fail closed. A transient network failure can receive one ordinary retry for robots only.
- Refuse robots-disallowed paths, HTTP 401/403/429, cross-host redirects, non-TLS crawl destinations, and unexpected content.
- Caps on bytes read, redirect depth, timeout and destination attempts; destination data are discarded after parsing the HTML title.
- Canonical URL IDs are SHA-256 of normalized host and path; URLs containing queries, credentials, or another host are excluded, and no arbitrary crawler follows document links recursively.
- All outputs are written atomically after parsing. A source unable to be retrieved generates an explicit skipped result, not invented content.

## Future work

1. Add curated additional sources (Vatican indexes, Catholic Culture, reputable university digitized editions) with individually reviewed parser rules and robots policies.
2. Review disputed historical attributions; normalize aliasing with an editorial authority file, add exact per-work dates only from reliable bibliographic sources; enrich from target titles or designated metadata fields rather than reproducing text.
3. Introduce incremental verification state across runs and backoff for transient failure; store canonical source-index time and exact direct verification time.
4. Integrate a scheduled review step into the site's existing release workflow: fetch missing public bibliographic records, validate, diff against current catalogue, report counts and candidate holds, then deploy only accepted records.
5. Improve semantic deduplication across alternate spellings and editions. The current title-author+URL dedupe does not claim to identify all translations or textual variants.
