# Benedict’s Catholic Library Discord companion

Private, on-demand slash-command search for the existing public library. Does not
read messages, members, accounts, private reading lists, or user database. No
AI answers, no generated quotations, no privileged Discord intents.

## Commands

- `/library catalogue query:papal primacy` applies the same exact known-topic
  behavior as the website, otherwise ranks titles, authors, topics, metadata
  and the website's synonym groups. Links go directly to the catalogue record.
- `/library text query:chair of Peter` searches all words (AND) in SQLite FTS5
  over verified hosted edition text. Displays a brief literal excerpt, edition
  title/author/publication, PDF page or TXT reader chunk and reader link.
- `/library help` explains access and scope.

Replies are ephemeral, per-user throttled (two commands per ten seconds),
and mention-safe. Searches are limited to twelve words / 120 characters,
five results. Text snippets preserve the indexed text, though whitespace is
condensed and Discord markdown characters escaped; they are not new translations.
PDF page is physical PDF page number, not necessarily printed page number;
TXT uses the same 12,000-character chunk segmentation as site. The current
TXT reader doesn't deep-link to a chunk, so the result identifies the chunk to
select. PDFs link directly with #page.

## Index and rights

The only HTTP requests are fixed, HTTPS, no-redirect public endpoints:
`/catalog.json` and `/api/reading-room` on benedictscatholiclibrary.com.
The bot independently validates each published public-domain edition's ID,
metadata, reviewed rights statement, format, length, and SHA-256 against bytes
from the existing archive volume, which is mounted **read-only**. No external
sources, arbitrary URLs, private DB or unapproved archive documents are
searched. The FTS database is in a separate persistent bot volume. Published
eligibility is refreshed every ten minutes at most, and rechecked every five
minutes before queries; on public eligibility request failure text search
fails closed. Removed or revised editions are pruned on index refresh. TXT
is parsed directly; PDF text extraction is isolated in a process limited to
512 MiB address space, 60 CPU seconds and 90 elapsed seconds, 2,000 pages and
24 MiB extracted text. No OCR, scanned-image-only PDFs skipped. Initial
indexing can take several minutes; extraction errors do not invent text.
Index refresh logs counts, never token or queries. There is no server port
or webhook.

## Create and install the Discord application (administrator action)

1. Open [Discord Developer Portal](https://discord.com/developers/applications)
   and create **Benedict's Library**. Under Bot, keep all privileged gateway
   intents disabled. Do not enable Message Content.
2. In Installation / OAuth2 select Guild Install with scopes `bot` and
   `applications.commands`. For bot permissions grant only Send Messages
   and Embed Links (integer 18432); no Administrator, role/channel management,
   bans or membership permissions. Restrict to the library server. Use its
   installation URL to authorize it there. Check the actual target server
   before installing.
3. Enable Developer Mode in Discord and copy the server ID (right-click
   server icon, Copy Server ID). Use it as `GUILD_ID`.
4. In Developer Portal / Bot, generate/reset a token if necessary. Copy it
   **directly into the private Hostinger Docker Manager project's environment**
   as `DISCORD_BOT_TOKEN`. Never paste it into public GitHub, Discord,
   screenshots, shell history, chat, or a committed Compose file. If leaked,
   reset promptly. No existing token is included in this repo.
5. Start the service and test the commands in a suitable server channel.

## Hostinger pull-only Docker Manager

Publish this directory to the existing public source repo as `discord-bot/`.
Choose the exact commit SHA and compute the SHA-256 of the tar.gz response
from `https://codeload.github.com/BelialRunnerX/catholic-library/tar.gz/<commit>`.
In an independent Docker Manager project, use `compose.hostinger.yaml`
unchanged and supply these private environment variables:

- `BCL_SOURCE_COMMIT`: pinned commit (40 lowercase hex).
- `BCL_SOURCE_SHA256`: pinned tar digest (64 lowercase hex).
- `BCL_ARCHIVE_VOLUME`: exact existing Docker volume name, not a path; see
  existing library deployment configuration. Do **not** create a second
  archive or copy the private bookshelf database.
- `DISCORD_BOT_TOKEN`, `GUILD_ID`: as above.

Bootstrap checks source digest before extraction, installs pinned top-level
dependencies into separate persistent volume. Bot starts as non-root, mounts
code and the archive read-only, and uses a separate writable search index.
No changes to library HTTP service or its database, reverse proxy, SSL,
DNS or ports. Updating only this bot project does not redeploy the website.
If the archive volume is not ready, deploy after it exists, and confirm
rights-approved website endpoint publishes the same editions. If there are
no approved editions, catalogue search still works.

Dependencies pinned at the application level; the Python base image and
transitive dependency versions are not immutable digests. For stronger
supply-chain reproducibility, lock transitives with hashes and pin the tested
base image digest on release. No credentials should ever be put into the
source repository.

## Local test

```sh
python -m unittest discover -s tests -v
python -m py_compile search.py pdf_worker.py bot.py
```

Real Discord connection and Hostinger deployment require the authorized
server installation, secret and externally provisioned archive volume.
No deployment or command registration has been performed by the code author.
