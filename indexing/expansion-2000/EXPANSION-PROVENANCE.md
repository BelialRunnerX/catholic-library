# Benedict's Catholic Library: 2,000-resource expansion

Input snapshot: 886 records at `bcl-vps/public/catalog.json`. Output: 2,000 new stable URL-derived IDs, 2,886 total; existing rows unchanged. New records cover books, original treatises, individual sermons, papal catecheses, and substantive Church documents; they are **not** all book-length works. Distinctness means canonical destination URL and normalized work-title/author family, with cross-language aliases for major classics; historical editions, collections with their own bibliographic identity, and named individual sermons/catecheses are catalogued separately. No claim of exhaustive manual title/translation equivalence review.

## Source verification and selection

- Vatican: 621 records, taken from actual official collection indexes, including 139 encyclicals, 14 apostolic exhortations, and named catecheses and doctrinal documents. Large Latin diocesan administrative-act sets and other routine administration are excluded. Authority labels distinguish Church documents, papal catecheses, and teaching; inclusion is not a dogmatic classification.
- Newman Reader: 250 distinct named sermons from its live collection pages. The 229 from Newman's Anglican period carry that explicit label and are historical witness, not Catholic magisterium.
- Project Gutenberg: 98 historical books from their official machine-readable offline catalog. Anti-Catholic polemics, fiction, unrelated titles and duplicate variants screened; no bulk fetching of individual ebook pages.
- Aquinas English Archive: 26 distinct treatises/commentaries from its live index (not chapters or questions within a book).
- Tertullian Project: 10 named distinct ancient Christian works from its live Fathers index.
- Internet Archive: 995 scans representing distinct bibliographic work families, drawn from institutional library collections and historical publication years 1450–1929, excluding flagged access-restricted items. Original-language and English editions, patristic texts, reference studies, theology, spirituality and historical councils/legal material are included. Historical legal materials are not contemporary legal advice. Metadata-driven inclusion is not a doctrinal endorsement. Ranking prioritizes patristics, theology, named historical authors, Catholic subjects and English/Latin resources. Original archive identifier, collection, publisher/edition, scan image count and subject metadata preserved in each row.

All new links are source-index confirmed. No evidence that every individual destination remains freely downloadable; this is explicitly recorded per row. Free public index listing and metadata access-restriction exclusion are not equivalent to a guarantee of full-text rights. Links and bibliographic data only, no protected full-text copying. Automated transport honored robots and host pacing; Catholic Culture author-result path disallowed by robots, therefore excluded. Corpus Thomisticum's chapter links were not inflated as independent works.

## Validation

- Exactly 2,000 new rows with nonempty title, author, topics, metadata verification/provenance, HTTPS URL.
- Unique IDs across merged 2,886 rows, new normalized URL and author/work families unique against 886 baseline.
- 292 draft candidate duplicate matches suppressed in the selection pass; additional archive scan family dedup occurred upstream.
- 886 baseline entries unchanged byte-for-data (parsed JSON equality).
- Source distribution and category counts in `expansion-report.json`.

Source index examples: https://www.vatican.va/content/leo-xiii/en/encyclicals.index.html ; https://www.newmanreader.org/works/parochial/volume1/index.html ; https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv ; https://isidore.co/aquinas/ ; https://www.tertullian.org/fathers/ ; https://archive.org/advancedsearch.php . Each item contains its specific originating source index and direct destination.

## Reproduction

Run source collectors and filters in this folder, with Python 3, then `python merge_expansion.py`. The current output is a snapshot, not an indefinitely live index. Re-run against the actual current catalogue before adding in future. Three additional suggested sites are queued for a later verified batch: Institute of Catholic Culture, Catholic Route and Church Fathers. Do not deploy automatically without reviewing and deduplicating against the current production base.
