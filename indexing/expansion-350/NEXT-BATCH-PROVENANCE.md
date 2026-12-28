# Continuing catalogue: incremental 350-record batch

Base snapshot: 2,892 records from bcl-vps/public/catalog.json. Delta is next-delta.json; no base rows edited or overwritten. The resulting total, if the live base is unchanged, is 3,242. Re-deduplicate against current base at publish time.

## Sources and verification

- ChurchFathers.org: 29 named topical collections of Catholic patristic apologetics; actual links on live publisher homepage; classified as secondary topical references, not independent ancient primary works.
- Institute of Catholic Culture: 60 named education destinations, 8 courses and 52 lecture/series pages, exact publisher page titles and URLs discovered via public web search. The publisher advertises education at no charge and membership for wider classroom/library access. Records say a free account may be needed. Direct HTML is a JavaScript shell, and browser navigation timed out; no login attempted and no hidden endpoints accessed. Source path variants (course/event/talk) collapsed to one slug.
- Vatican: 32 ITC study documents, explicitly distinguished from magisterial definitions, and 20 Pontifical Biblical Commission documents (often Latin historical editions, original date and historical context flagged). Live official document indexes.
- Tertullian Project: 35 named ancient Christian works/translations from public index. Historically disputed and non-Catholic theological authors are explicitly distinguished from authoritative Catholic doctrine.
- Internet Archive: 174 additional historical institutional-library scan work families, source metadata and scan provenance retained from previous batch's authorized public index. Ranked toward patristic, theological and devotional material, screened for additional duplicates and irrelevant/hostile titles. These are reference or historical works, not an endorsement.
- Catholic Route: its homepage and sitemap returned only the JavaScript application shell and root URL; no discoverable independent article direct links in public index. Existing Other Sources link remains the honest entry; no fabricated resources.

No full-text content copied. This batch adds books, commission studies, historical texts, topical resource collections and modern lectures, not 350 new book-length works. All 350 have direct source links and metadata provenance. No claim of individually opening every destination.

## Tests

- 350 unique new stable identifiers, no canonical URL or normalized title/author family collision with 2,892-row base; 807 duplicate candidate rejections.
- All 350 have HTTPS destination, nonempty tags and source index/provenance.
- Source counts and verification classification in next-report.json.
