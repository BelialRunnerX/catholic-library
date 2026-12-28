# Benedict's Catholic Library — independent VPS edition

Public searchable Catholic catalogue with 3,259 records at December 28, 2026, a dedicated /catalogue and collections directory,
source filters and Other Sources; private account-only
cross-device bookshelves and username/password accounts powered by FastAPI and SQLite.
No ChatGPT Sites, Supabase, third-party account service, email, analytics, or cloud DB
dependency. The independent app only needs Python and two maintained dependencies.

## Verify locally (never use insecure settings in production)

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
BCL_ORIGINS=http://127.0.0.1:8765 BCL_INSECURE_DEV=1 \
    BCL_DB_PATH=./data/dev.sqlite3 uvicorn app:app --host 127.0.0.1 --port 8765 --no-access-log
```

Open http://127.0.0.1:8765. Browse and filter without logging in; open My Bookshelf,
sign up with a username and at least 12 password characters, save catalogue items
or manually enter books, change status and ownership, export privately, and sign out.
Accounts use usernames, not email. Email verification and forgotten-password
recovery are deliberately not configured; users should retain passwords in a password manager.

## Deploy safely on the existing Hostinger VPS

1. Inspect the VPS first: existing proxy, listening ports, running services and
   Docker/Compose availability. Prefer **one** existing reverse proxy. Never replace
   the global proxy config, restart unrelated services, or expose a new public port
   just for the app. Keep other sites and SSH untouched.
2. Copy this folder (without private local databases, `.env`, or test credentials)
   to a dedicated directory. Copy `.env.example` to `.env`; choose a free local port
   and exact public HTTPS origin(s). The production default is HTTPS-only cookies.
3. From that directory, run `docker compose config`, then
   `docker compose up -d --build`. It binds only to 127.0.0.1 on the host (default
   8765) and keeps account data in a named private Docker volume. The image is
   non-root and read-only except the data volume and temporary filesystem.
   `curl -f http://127.0.0.1:8765/healthz` should return `{"ok":true}`.
4. Determine the *actual* proxy source IP reaching the container. If Docker sees
   the host as the bridge gateway, use that exact address (plus 127.0.0.1 if needed)
   for `BCL_PROXY_TRUST`, not wildcard or untrusted internet addresses. The existing
   proxy must overwrite client-supplied forwarding headers. Without trusted
   forwarding, rate limits are conservative and aggregate requests behind the proxy.
5. Add a **new**, domain-specific site block to the existing Nginx/Caddy proxy.
   Examples in `deploy/`; adjust the selected loopback port. Arrange TLS through
   the existing proxy/Hostinger-supported service; Nginx example assumes issued
   certs for both apex and www. Use `nginx -t` or `caddy validate` before reload,
   never start a second process competing for :80/:443. Redirect www to apex to
   keep one canonical session origin.
6. Point Porkbun DNS A for `@` to the verified VPS IPv4, and `www` CNAME to the apex
   (or the existing proxy's documented DNS targets). Do not add an AAAA record unless
   the server actually serves that IPv6; preserve MX/TXT and other unrelated records.
   Remove only conflicting old web-hosting DNS records after inspection. Wait for
   DNS/TLS and verify HTTPS for both names.
7. Test the public endpoint, account creation/login, add/change/delete shelf item,
   sign-out and re-login/persistence, CSRF and two-account isolation. Use a disposable
   test account and clean up its test books; never test private existing account data.

## Accounts / security details

* Server-side opaque random session IDs; only SHA-256 session token hashes are stored
  in SQLite. Sessions expire after seven days and are rotated on login; logout revokes
  the session server-side. Cookies are Secure, HttpOnly, SameSite=Lax, __Host-prefixed
  in production; no secrets in repository or client storage.
* Passwords use salted scrypt N=32768,r=8,p=3 (distinct 16-byte salts and 32-byte
  derived keys); no plaintext passwords, emails or third-party analytics are stored.
* Same-origin requests, pre-auth double-submit CSRF, and per-session CSRF enforced for
  every state change. API results are private/no-store, no CORS permissions. All SQL
  parameters bound. Per-user queries and composite primary key on user + item ID;
  item IDs can be reused across accounts without leaking records. No URLs are fetched
  server-side; optional HTTPS links open in the visitor's browser.
* DB-backed login/signup rate limits per client/account and globally; bounded request
  and field sizes, private SQLite volume, browser security headers. Reverse proxy
  should add request/concurrency limits for public traffic as appropriate. No password
  reset or email verification until intentionally configured.
* User-generated notes and books are private; JSON export is available in the account.
  Keep production backups private and restrict direct DB access to administrators.

## Indexing / upgrades and backup

`public/catalog.json` is the authoritative static resource list for this copy. Merge
new independently verified records after deduplicating URLs/IDs and retaining stable
catalogue IDs; deploy only metadata, not external copyrighted full texts. Do not
replace the database or run `docker compose down -v` on upgrade. Update files,
rebuild the app, and validate the same services. Back up SQLite via the online backup
API, not a raw copy of a live WAL database. Store backups in a private location,
not in the repo or public folder. For a host-based installation use
`python deploy/backup.py /private/data/library.sqlite3 /private/backups/library-DATE.sqlite3`.
For the Docker volume, securely mount it read-only into a separate Python backup
container with a private backup destination, then run the same backup helper.
Restoration should be offline with an explicit maintenance window and integrity check.

Use the bundled sample proxy configs only after inspecting the concrete existing VPS
configuration and certificate mechanism. No external server has been modified by this build.

## Patristic indexing provenance
The current public catalogue has **886 records** (668 curated links plus 218
publisher-index-confirmed additions; 8 of the 218 additionally checked as actual
HTTP destinations and HTML titles, and 210 not individually checked). The separate
389 review candidates are deliberately excluded from publicly displayed resources.
Public search exposes link-verification status and each new record includes source
index, edition information, and verification notes. Research scripts, the
transport/duplicate/review data, and manual curation provenance live under
`indexing/`, not web-served routes. Run the documented
`indexing/scraper/ingest.py` pipeline with honest limits and review flags, then
`python indexing/merge_catalog.py` after checking the report. Only the
index-confirmed reviewed list is merged; the script is idempotent and checks
IDs, normalized URLs, title+author, verification fields, and the review queue.

### Subject-tag precision (v2)
Entering an existing tag in the main search bar uses exact, case/diacritic/punctuation-normalized subject matching, not keyword or synonym expansion. Subject chips and the dropdown combine conjunctively with other active filters. All other searches score catalogue text as before. Subject relevance identifies content addressed by the linked work/edition; it is not an endorsement of its claims or proof of doctrinal authority. The focused Papal primacy review is documented in `indexing/primacy-tag-review.json`; all 13 tagged records have specific textual evidence. Run `node tests/test_catalogue.js` for search and filter regressions.

### Host-owned Reading Room (v3)

The app includes a Reading Room and catalogue links to **related** hosted editions when available. The actual 32 MB collection is a separate deliverable and must not be copied into this Git repository, Docker image or account database. The default deployment exposes zero hosted editions.

1. Confirm the VPS's hosting jurisdiction and the redistribution permissions of each edition first. The starter archive's manifest establishes US underlying public-domain status, not worldwide rights. Project Gutenberg copies remain free and unmodified with their original notices and license; do not charge for reader or download access. If not cleared for the VPS jurisdiction, do not mount/enable the archive. Use external catalogue links instead.
2. Copy the validated archive's `manifest.json` and `files/` to a separate host directory (suggested `/srv/bcl-archive`). Keep evidence and SHA256SUMS privately alongside the staging archive, and verify checksums before publishing. Grant UID/GID 10001 directory traversal and file-read permissions, never write permissions. Do not alter the original book bytes. No credentials or account data belong in this directory.
3. Set `BCL_ARCHIVE_HOST_DIR=/srv/bcl-archive` and, **only after the review in step 1**, `BCL_ARCHIVE_RIGHTS_APPROVED=1` in the private deployment environment. Run `docker compose -f compose.yaml -f compose.archive.yaml up -d --build` using the same Compose project as the existing site; the named bookshelf DB volume remains unchanged. The optional override mounts the archive read-only.
4. Check `/api/reading-room` and the displayed Reading Room. Missing or altered files and unsupported rights/types are omitted, not advertised. Every served file is checked against manifest size, media type, SHA-256, allowed edition IDs, path and rights policy. The initial 11 edition IDs were explicitly reviewed; a new archive ingestion requires adding reviewed IDs to `reading_room.py` following the same validation rules. Reader pages are presentation chunks, not print pages; download always returns original bytes. PDFs support single byte ranges and a built-in browser viewer where supported, with a normal download fallback.

No access to the archive requires login. Source URLs, editorial provenance and rights notices remain visible. Related catalogue links identify the underlying work but never imply the same translation or complete text; the adapted Spiritual Exercises has no exact match. Restrict the host archive directory to trusted administrators and mount read-only in the container. Tests: `python -m unittest discover -s tests -v`, `node tests/test_catalogue.js`. Browser-native PDF viewer behavior still needs a deployed-browser smoke test.

### Reading Room v5: 40 reviewed historical originals
The combined deployment manifest in `deploy/hosted-archive-manifest.json` includes 40 editions (39 TXT and 1 original PDF; 77,066,472 bytes), including the original Edinburgh Ante-Nicene Christian Library and Nicene/Post-Nicene volumes. The 40 original bytes are **not** in application source or image. The separate `bcl-hosted-archive` transfer payload has an identical manifest and checksums. All Internet Archive OCR records explicitly identify OCR quality and advise checking the scan for citation.

**Preferred deployment without a file upload:** after confirming US hosting and free redistribution conditions, set `BCL_ARCHIVE_RIGHTS_APPROVED=1` and use the optional named-volume override:
```sh
docker compose -f compose.yaml -f compose.archive-volume.yaml --profile archive-fetch run --rm archive-fetch
docker compose -f compose.yaml -f compose.archive-volume.yaml up -d --build library
```
The one-off downloader fills `hosted_archive` with only the reviewed source bytes, uses the same persistent volume the library then mounts read-only, rate-limits acquisition, validates HTTPS source and redirect hosts, exact lengths and SHA-256, and never clobbers existing files. A failure prints an explicit per-edition error; retrying skips existing verified files. Missing/invalid files are never advertised. The Docker volume's directory ownership comes from the image's UID 10001 archive directory. No port or server is created for the fetch service. For Docker Manager, combine the base Compose services and named-volume overlay into the same project; run the optional one-off archive-fetch service separately from the web service, or execute `python /app/deploy/fetch_archive.py --archive-dir /srv/bcl-archive --confirm-us-hosting` in a one-off container with the archive volume mounted writable. The main web container must stay read-only. Retain the existing library_db volume and reverse proxy configuration.

Alternatively pre-stage the separate archive payload and mount with `compose.archive.yaml`. Verify `sha256sum -c SHA256SUMS` from its root first. No new PDF renditions from OCR are supplied: the original Trent scan is an authentic historical PDF; text editions remain text, rather than presenting AI- or OCR-derived layout as a historical facsimile.

### Integrated PDF-only reader (v6 candidate)

The public Reading Room now lists **only** verified PDFs: original facsimile scans or separately marked typeset editions of historical text. Original text files remain in the read-only archive for internal ingestion/search and publisher provenance; the public TXT endpoint is removed. The original Trent PDF remains available even without a derivative manifest. As each approved text edition is converted, the archive publisher atomically supplies a schema-1 `pdf-manifest.json` containing an approved edition ID, `pdfs/<edition_id>.pdf`, exact length and SHA-256, source SHA-256, kind, note and PDF page count. The server checks the original anchor against the packaged reviewed manifest, actual source file, derivative path, digest, format and size. Missing, mismatched and unapproved files are never listed. The PDF response supports HEAD and byte-range streaming, with proof caching based on immutable read-only file metadata. The archive publisher and web service must share the same persistent archive volume; only publisher writes to it.

PDF.js 5.6.205 is locally vendored from the installed official Mozilla package under `public/pdfjs/`: minified module/worker, CMaps, standard fonts, ICC profiles, WASM/fallback assets and their licenses. Keep these assets and the Apache-2.0 LICENSE intact in each release; no CDN or browser-side third-party connection is used. No npm installation/build is required. The application's narrowly scoped vendor routes serve JS and WASM with proper MIME types and local CSP worker/wasm allowance; do not weaken global CSP. Browser compatibility fallback uses same-origin inline native PDF, with independent download link.

The responsive viewer has real page navigation/number, fit-width and percentage zoom, optional fullscreen, searchable embedded text with page matches and cancellable progress, and last-page restoration stored locally on the device. It does not promise OCR for image-only scans. PDF page numbers may differ from original print numbers, especially for typeset derivatives. Keep free/no-charge distribution and original source/edition notices. Test `python -m unittest discover -s tests -v` and `node tests/test_catalogue.js`. Actual Trent scan tested by PDF.js Node rendering/text search and local HTTP range requests; browser-device smoke still needed in deployment.

### Local PDF assets and publishing
The released PDF.js 5.6.205 and redistributable DejaVu/Noto fonts are stored in an exact checksummed, split gzip bundle under `deploy/vendor-assets/` (licenses included). Before running a checkout, run `python deploy/unpack_vendor_assets.py` to reconstruct the actual files in `public/pdfjs/` and `deploy/fonts/`; this is network-independent and verifies every asset, is idempotent, and refuses modified or missing parts. Use `pip install -r requirements-pdf.txt` only for the internal PDF publication worker, then `python deploy/publish_pdf_editions.py --archive /srv/bcl-archive --jobs 2` on the reviewed archive. Verified original source text is retained; derivatives are explicitly identified in the PDF reader, and the original Trent scan remains unchanged.

## Full-text archive research

The isolated offline worker `python deploy/build_text_index.py --archive /srv/bcl-archive` builds an atomic SQLite FTS5 index of verified, rights-reviewed hosted PDFs, not external links or private records. Search supports phrase and edition filters; results link to an exact PDF page, with OCR caveats. The app reads the bounded index on its read-only archive mount. No OCR is run by this worker; blank or unreadable pages remain unindexed. It enforces the same 20% minimum free disk buffer and checks capacity before writes. A missing or interrupted index leaves browsing and downloads available.

### Private saved PDF pages
The integrated reader remains open without an account. An authenticated reader can explicitly save the current successfully rendered PDF page; the marker is stored only in the private account database and is keyed by user, edition ID and exact PDF SHA-256. A direct page/search-result link takes precedence over a saved page. The bookshelf lists saved markers, supports removal and exports them with the user's own bookshelf; stale or missing editions cannot silently resume another PDF revision. No device-local page persistence is read or written. POST/DELETE require the same session, origin and CSRF checks as the bookshelf, and the server validates exact file identity and page bounds. Test the account and PDF behavior with `python -m unittest discover -s tests -p 'test_reading_progress.py'` and the isolated actual HTTP flow with `python tests/http_progress_smoke.py` from the repository root.

Historical PDF originals use the existing bounded PDF size limit (100 MB), while source text retains its lower 30 MB limit. An exact SHA-matched text index supplies known page counts temporarily missing from the PDF publication metadata; no unverified pages or stale editions are counted.

### Private PDF page notes

Signed-in readers can create one editable plain-text note per exact PDF viewer page, save or delete it, find notes in My Bookshelf, and export them with their shelf. Notes are private to the account (no local device persistence or public index). Their keys include the edition ID, SHA-256 of the exact PDF, and page number; an unavailable/revised edition leaves existing notes readable and removable but never reanchors them to different bytes. Each note is capped at 2,000 characters, and each account at 1,000 notes. Writes require the existing authenticated same-origin CSRF verification. Guests retain free reading and download access.

### Private PDF region highlights
Signed-in readers can select Draw highlight, drag a physical rectangle over the visible PDF (including scans without OCR), and explicitly save it. Each saved region is bound to the account, exact edition SHA-256, viewer page and unshifted intrinsic PDF viewport coordinates (millionths of page width/height); it is redrawn at each zoom without altering the original bytes. Highlights can be removed from the page or account bookshelf and included in the private export. Stale editions are marked unavailable, never reanchored. The guest reader requires no account. Rectangles are not asserted to be text quotations; they preserve the scanned region.

### Citation drafts and exports
The catalogue Details & citation panel formats the linked source in Chicago, APA, MLA, or BibTeX. The Reading Room generates the same formats for the exact hosted historical edition, tracks the rendered PDF viewer page, and offers a separate field for manually verified printed pagination. This distinction matters for scans with unnumbered covers or front matter. Drafts preserve source-supplied author names and translator/editor credits rather than guessing name inversions, edition dates, or publication fields. They include the exact local viewer URL for hosted editions; original source link is shown separately. Copy or download a text or BibTeX draft, and review any missing metadata and formatting before publication.

### Evidence / source roles

The catalogue now distinguishes the recorded authority label from a conservative research role. The role facet is exact and combines with existing filters. Ordinary classifications are derived from existing catalogue metadata and marked as such, not as individual scholarly determinations. Reviewed Chalcedon and Augustine/Orange records explicitly distinguish primary text, council proceedings and editorial material. The Augustine/Orange reader shows source-section ranges only for the exact verified PDF SHA-256 and page count, and passage results can carry that context. Page ranges identify components, not the authority of every sentence; verify the source before quoting. The linked Chieti dialogue is a later comparison, not a council decree or a magisterial definition. No new catalogue IDs or archive files are introduced by this feature.

### Private Archivist desk

`/archivist` accepts resource suggestions from signed-in library accounts, with per-account limits, same-origin CSRF, and private status tracking. Suggestions never write the catalogue or archive. The review queue is limited to explicitly appointed curators and publishers. Curators annotate edition identity, reuse status, evidence and exact subjects; publishers can additionally record a hold, linked-only, or hosting-eligible review decision, or merge matching edition candidates. Even hosting-eligible decisions require the ordinary source/rights/checksum review pipeline before publication. No server-side fetch of submitted URLs; source references are shown as untrusted text. No Discord integration.

Roles are fail-closed by default: ordinary signup cannot appoint a reviewer. A trusted server operator can grant or revoke a role on the existing account only, using its verified numeric ID and exact username: run `python archivist.py <user-id> <exact-username> curator|publisher|contributor` inside the existing library container. Never grant based on a self-selected username alone or commit credentials. The existing private database volume persists roles, suggestions and review decisions; assigning a role changes only that account's Archivist access. Contributor status revokes the review role. Never use the catalogue or publisher process to execute user-submitted content.

### Catalogue coverage and quality audit

The public `/coverage` page separates live catalogue/available-PDF totals from a dated metadata audit. Run `python indexing/quality_audit.py --check-links --private-output /path/to/private-audit.json --public-output public/catalogue-quality.json` from the project when approved to check a bounded sample. The default (omit `--check-links`) makes no outbound requests. The link sample is at most twelve already-indexed HTTPS records from three allowed publisher hosts, checks robots rules, honors crawl delays, refuses redirect destinations, and reads at most a small response prefix. Never treat a one-time HTTP status as confirmed broken, never infer rights or accuracy from a response, and never automatically merge or delete records. Private detailed candidate groups and link outcomes are not published; only aggregate counts and limitations are public. Distinct editions always require human review. Keep the dated snapshot labelled separately from live holdings; refresh through the next reviewed release.

### Narrow-screen and keyboard reading
The catalogue uses normal-flow navigation on narrow screens, wrapped touch targets and directional focus when opening or closing filters, dismissing a named record dialog or changing result pages. Native checkbox facets and exact filtering semantics remain unchanged. Reduced-motion preferences suppress smooth scrolling. In the PDF reader, the facsimile remains the source of record; the collapsible current-page text panel extracts the embedded text only on demand, preserves Unicode and line breaks, and drops stale responses during page changes. It is not a tagged PDF, OCR correction or verified reading-order conversion. At higher zoom the image region may pan independently without forcing horizontal page-wide scrolling. Download and direct viewer links remain available. Reference tests cover focus/selection and stale or empty text extraction; an isolated real-browser fixture tests widths 320, 390 and 1440 when Chromium is installed.
