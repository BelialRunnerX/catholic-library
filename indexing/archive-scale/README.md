# Benedict's Catholic Library: large historical PDF acquisition

This is the independent, resumable acquisition workstream. It does **not** edit
the live website, download books during discovery, publish files, access private
accounts, upload files elsewhere, or infer copyrighted content is public domain.
It preserves economical original PDF scans (<=20 MiB) wherever practical. For larger scans, it preserves the verified canonical complete OCR derivative and uses the already tested searchable PDF typesetter, transparently labeled. Never reconstruct or paraphrase text.

## What is available now

`candidates.json` contains 2,985 distinct title/first-author/volume keys filtered
from bounded searches of the University of Toronto / Kelly Library and Princeton
institutional collections. Each candidate has an Internet Archive identifier,
item and metadata URL, complete bibliographic metadata, source collection,
institutional catalogue copyright flag, date, stable edition ID, and stable
catalogue ID (the same ext- hash convention used by the existing site).
The evidence is source-level **bibliographic discovery**, not a guarantee of
date on the scanned title page, PDF availability, uniqueness across variant
titles, or lawful redistribution outside the US.

The underlying catalogue search result counts were 1,219 for Kelly theology,
183 for Kelly spirituality, 2,112 Toronto patristic / church history, 1,828 Princeton theology, 1,888 Toronto English Catholic-subject records, and 1,439 Toronto monographs by selected Doctors/theologians. These counts overlap and include ineligible materials.
The 2,985 candidate count includes 2,043 distinct literal titles and 1,252 volume-bearing records, making duplicate/alternate-edition review crucial. It removes obvious serials, directories, ephemera,
genealogy, missing creators/publishers, nonhistorical or unspecified
publication dates, absent NOT_IN_COPYRIGHT flags, explicit restrictions and
duplicate title/author/volume combinations. The source catalogues also include
non-Catholic theological history; classify these as historical/reference
resources rather than magisterial instruction. Human review should prioritize
genuine whole monographs and unique substantial collected volumes, not
alternate printings, journal issues or articles padded to inflate totals.
Do not count a candidate, alternate format or duplicate scan as a newly hosted work.

Sources:
- https://archive.org/advancedsearch.php (documented search API)
- https://archive.org/metadata/<identifier> (item/file metadata)
- https://archive.org/details/kellylibrary (institution collection)
- https://archive.org/details/university_of_toronto
- https://archive.org/details/Princeton
- https://commons.ptsem.edu/faq (Theological Commons collection, historical rights context)
- https://doc-tools.readthedocs.io/en/ia-test-gsod/item-search-apis.html (IA API documentation)

## Stages and exact statuses

1. `python discover.py --pages 4 --rows 500`: cached catalogue discovery,
   2-second delay between bounded requests, no title content. Can continue
   to at most 8 pages per collection. Produces
   `catalogue-screened-not-file-verified`.
2. `python review.py --limit 100 --exclude-existing ../bcl-vps/deploy/hosted-archive-manifest.json`:
   individual item metadata inspection, at most three in-flight metadata calls and at least 2 seconds between new requests.
   Excludes already mounted source item URLs. Verifies institution contributor,
   exact bibliographic edition metadata, explicit historic copyright flag,
   US pre-1931 dates (a complete pre-1931 publication range accepted, note
   that particular volume year still requires title-page review), unrestricted canonical scanned PDF or complete provider OCR text, exact filename, provider SHA-1, MD5 and byte size. Retains source-to-derivative relation and source facts.
   Prefer canonical PDF <=20MiB; otherwise prefer canonical item
   `<id>_djvu.txt` (DjVuTXT derived from matching whole-book `<id>_djvu.xml`;
   <=16MiB, >=20KiB). If no eligible OCR exists, original PDF can be up
   to 30,000,000 bytes to fit current PDF publisher source limit (site max64MiB). Rejected files
   may have alternate lawful scans or valid full-text editions to use later;
   do not weaken rejection criteria blindly. Progress persisted after every
   inspected item. Transient provider failures retried on a later run.
   Use `--reviewed reviewed-economical.json` for the active economical batch.
   `reviewed-economical.json` records status `item-metadata-screened-awaiting-file-and-operator-review`.
3. Reviewer inspects the exact reviewed metadata JSON, verifies that the VPS
   hosting jurisdiction is US, and approves the SHA-256 of that JSON as a
   bounded batch. **Do not pass unreviewed candidate records as downloads.**
   Run on VPS, not this nearly full workstation:
   ```
   python -m pip install pypdf==6.21.4
   sha256sum reviewed-economical.json
   python fetch.py --reviewed reviewed-economical.json --reviewed-sha256 <actual-reviewed-sha256> \
     --staging /private/archive-stage --limit 25 --max-download-mib 1000 --confirm-us-hosting
   ```
   Downloader requests only fixed archive.org paths derived from validated
   source IDs; redirects must remain HTTPS on archive.org subdomains.
   Max 100 works or 8 GiB per invocation, default 25 / 1 GiB. At least
   3 seconds between downloads, per-download size/time caps and free space
   checks. No access bypass or arbitrary URLs. Bytes streamed into .part file,
   checked against provider byte length, SHA-1/MD5, local SHA256 computed;
   PDF magic and EOF plus bounded parser verify page tree, encryption and
   common active document actions; OCR text validated as UTF-8, no NUL,
   bounded length and word count, unmodified original bytes preserved. Files renamed only when valid; staged
   manifest persisted per success. No source PDF modifications. Failures
   never increment the success count or produce live records.
   Status `file-verified-awaiting-publication`. Provider checksum and
   structurally valid PDF establish exact complete transfer of provider file,
   not historical scan completeness or bibliographic correctness.
4. Final title-page/edition completeness and rights review. Compare first
   pages, printed publication date, author/translator/editor, edition,
   source scan image count if available, last pages/end matter; distinguish
   original from modern copyright-bearing supplements or incomplete scans.
   Review individual exact SHA-256 with explicit US-hosting approval and
   evidence. Sample operator decision file:
   ```json
   {"records":[{"edition_id":"ia-example","sha256":"<exact staged SHA256>",
     "approve":true,"hosting_jurisdiction":"US",
     "title_page_evidence":"Printed title page identifies author, publisher and 1890 edition.",
     "completeness_evidence":"First/end pages and scan pagination match the complete edition.",
     "rights_evidence":"Reviewed 1890 printed edition; no modern supplements or restrictions."}]}
   ```
   `python prepare_publication.py --staging /private/archive-stage --decisions approved-decisions.json --output /private/publication-plan`
   checks source file hash and structure again, writes **approved-manifest.json**
   with exact `validated-file` records and **approved-ids.json**, without
   copying files or editing the site. For approved OCR source records, invoke the existing PDF publisher on an isolated staging archive (source manifest is approved-manifest.json), then check its pdf-manifest.json has one verified searchable PDF per edition with matching source SHA256 and exact rendered PDF local SHA256. The source TXT is not a hosted-PDF success until that PDF exists and is live. A deployment worker merges these reviewed
   records into existing reader manifest and expands the reader's **explicit
   approved IDs** list atomically; retain legacy approved files. Do not
   allow all manifest IDs or unverified URLs by default. Map
   `related_catalogue_ids` to the actual matching catalogue IDs and dedupe
   existing editions before publication. Site reader/download routes should
   remain read-only and check recorded SHA256.
5. After addition: verify actual live reader and download routes / bytes,
   update counts from live endpoint, report separately eligible candidates,
   metadata-checked PDFs, staged verified PDF bytes, final published PDFs.
   No claim of hosting until live byte validation. Catalogue links alone
   do not fulfil PDF hosting target.

## Capacity and rate

This workspace has <0.4GB free; no mass source downloads here. Economical mixed source strategy likely requires a small fraction of the original-scan footprint: actual OCR sources often 0.5–2MiB; tested PDF renderer produced 51MB derivatives for 39 works (~1.31MB each). Retain source files plus derivatives. Estimate only after a substantial selected sample; a mixed 20% original scan / 80% OCR selection could be around 5–10GB plus backups and working headroom. Authentic
historical scans can be 20–64MB each. 1,000 at 40MB averages ~40GB plus
manifest/database, reverse-proxy/runtime and working space. Reserve at least
50–70GB free on dedicated archive storage if retaining original scans +
backup, or budget separate backup capacity; inspect existing VPS storage
and current services first. Do not fill boot volume. A failed file can be
retried independently. At 1MB/s 40GB takes >11 hours of transfer; at 5MB/s
>2h, plus metadata and PDF parsing. Provider traffic should be conservative;
stagger in batches, respect HTTP failures and retry later, avoid mirror
abuse or excessive concurrent requests. For >64MiB PDFs, do not split
them into bogus works; improve reader streaming/bounded verification
or choose a second legitimate complete scan only after review.
When only lawful complete TXT exists, use the separate historical
TXT-to-PDF renderer (clearly identify derivative and source SHA256);
do not label generated PDF as facsimile.

## Tests

`python -m unittest discover -s tests -v` covers rights screening,
institutional metadata, bounded PDF selection, safe stable IDs,
source URL/path/hash gating, actual PDF structure/digest validation,
OCR source selection/source-file lineage and checksum validation, and denial of unapproved publication. No network or paid service in tests.

## Actual private dry run

The Philocalia of Origen, 1911 Edinburgh T. & T. Clark, translated by Rev. George Lewis (title-page OCR evidence), source institution scan canonical OCR. Provider MD5/SHA1 matched the transferred 657,023 bytes; local SHA256 7457a8773acc1c4c9566463fbb12f66cee760d0fcbc60199cc6ac132a259059f. Existing PDF publisher rendered 212 pages, 574,082 bytes, exact non-whitespace text extraction, 1.01s. Private test path /tmp/bcl-scale-dry-run; cover and representative page visually inspected. No live publication or final completeness approval.

### Frozen next batch (25 whole historical OCR sources)

next-batch-ids.json selects 25 substantive historical works/collected volumes
that are clear of the simple existing-title overlap screen; final overlap
inspection still required. next-batch-reviewed.json freezes source metadata
and expected 29,921,498 bytes (28.5MiB) across 25 canonical full-book OCR files.
Exact source-review digest:
8635bf39f96c90f77155475ace3884632ea497639af59d46085b44f67aa86e89.

Run python title_page_review.py --reviewed next-batch-reviewed.json --selected next-batch-ids.json
to retrieve only bounded 32KiB initial text per selected candidate. Source links
and exact provider checksums retained; no file claims. The
title-page-evidence.json checkpoint contains OCR front matter, year candidates
and HTTP range status. title-page-human-review.json contains only actual
reviewer bibliographic observations from available evidence. These deliberately
are NOT approval decisions: full source transfer, title page/completeness,
rights, and per-file review remain necessary for public hosting. No invented
translation or newly corrected OCR. audit_uniqueness.py flags potential
overlap; exclude alternate editions from the unique work goal until verified.

For this batch, after root approves exact source metadata SHA for acquisition,
run fetch.py on isolated VPS staging path (not live web directory), e.g.
python fetch.py --reviewed next-batch-reviewed.json --reviewed-sha256 8635bf39f96c90f77155475ace3884632ea497639af59d46085b44f67aa86e89 --staging /private/archive-scale-stage --limit 25 --max-download-mib 64 --confirm-us-hosting
The app commit need not be fixed at this step; the exact source metadata
manifest is pinned, and separately the actual staged file SHA256s are bound
in the operator's final edition decisions. Run prepare_publication.py only
with those decisions approved. Use current production staging PDF publisher
for text derivatives and retain both manifest links and exact source hashes.

Production release: the first 10 actual source files were individually approved with exact SHA-256 and titre/end evidence; included under first10-approved-decisions.json. Candidate-only checkpoints are intentionally withheld from the public repo. Generate your own staged candidate files by running discovery and review as documented. The live manifest expands to 50 vetted records with a separate pinned eligible-ID manifest. No unapproved work is advertised as hosted.
