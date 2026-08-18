# A database for Claude Desktop

[![Claude Desktop](https://img.shields.io/badge/Claude%20Desktop-connectors-d97757?style=flat-square)](https://claude.ai/download)
[![Engines](https://img.shields.io/badge/engines-15-2d7ff9?style=flat-square)](https://freebase.cloud)
[![Setup](https://img.shields.io/badge/setup-UI%20only-555555?style=flat-square)](#adding-the-connector)
[![MCP](https://img.shields.io/badge/MCP-streamable%20http-4b32c3?style=flat-square)](https://modelcontextprotocol.io)
[![License](https://img.shields.io/badge/license-MIT-0aa?style=flat-square)](LICENSE)

Claude Desktop can talk to a real database — read from it, write to it, and pick up next week where
you left off — as soon as you give it a custom connector pointing at one. This repository walks
through that setup end to end, using [a free instance](https://freebase.cloud), and then covers the
parts that go wrong.

It is written for the Desktop app specifically. If you are looking for the Claude Code equivalent,
that is a different flow (`claude mcp add`) and a different set of failure modes.

## Before you start

- Claude Desktop installed and signed in. Any plan works, including Free.
- [A free account](https://freebase.cloud). No card, and the sign-up produces a running instance
  rather than a provisioning queue.
- A rough idea of what you want to store. This matters more than the engine choice — see below.

## Choosing an engine

Fifteen are available. Most people want
[PostgreSQL](https://freebase.cloud/free-postgresql-cloud-instance), and most people who want
something else already know it.

| Engine | Version | Dialect | Reach for it when |
|---|---|---|---|
| PostgreSQL | 16.2 | SQL | Default answer. Tables, joins, JSONB, and everything reads well in a chat. |
| [MySQL](https://freebase.cloud/free-mysql-cloud-instance) | 8.0.36 | SQL | Your other systems already speak it. |
| MariaDB | 11.3.2 | SQL | MySQL-compatible; useful as a migration target. |
| SQLite | 3.45.1 | SQL | Small, single-purpose datasets. The least ceremony of any option here. |
| MongoDB | 7.0.4 | Document | Notes and extracted structure whose shape keeps changing. |
| Redis | 7.2.3 | Key-value | Counters, rankings, and notes that should expire on their own. |
| Elasticsearch | 8.12.0 | Search | Full-text over a corpus you keep adding to. |
| [ClickHouse](https://freebase.cloud/free-clickhouse-cloud-instance) | 24.1.5 | Columnar | Aggregations over a lot of rows, quickly. |
| [Cassandra](https://freebase.cloud/free-cassandra-cloud-instance) | 4.1.4 | Wide-column | Time-partitioned writes; CQL practice. |
| DynamoDB | 2024.1 | Key-value / doc | Single-table design experiments. |
| Neo4j | 5.17.0 | Cypher | Relationships are the data — people, dependencies, citations. |
| InfluxDB | 2.7.4 | Flux / InfluxQL | Sensor and metric series. |
| Prometheus | 2.50.1 | PromQL | Monitoring data and alert-rule prototyping. |
| TimescaleDB | 2.14.2 | SQL | Time-series with PostgreSQL semantics intact. |
| CockroachDB | 23.2.4 | SQL | Distributed SQL, PostgreSQL-compatible surface. |

PostgreSQL, Redis and MongoDB additionally accept connections from ordinary clients over their real
wire protocols — `psql`, `redis-cli`, `mongosh` and every driver built on them. The other twelve are
reached over HTTP and MCP. If you expect to point a desktop GUI at the same data later, that is a
reason to pick from the first three.

## Getting the endpoint

1. Sign up on [the accounts page](https://freebase.cloud).
2. Create a session and pick your engine.
3. Open **Settings → MCP → New Token**.
4. Select the connection you just made and copy the URL.

```
https://freebase.cloud/api/mcp/YOUR_TOKEN
```

Note the shape: the token is a segment of the path, not a header. That is why Claude Desktop's
connector dialog — which asks for a URL and nothing else — is enough to authenticate.

Treat the URL as a password. Anyone holding it can read and rewrite that database. If it ends up in
a screenshot or a shared doc, issue a new one from the same Settings screen.

## Adding the connector

1. Open **Settings** — `⌘,` on macOS, `Ctrl+,` on Windows.
2. Go to **Connectors**. Newer builds file this one level in, as **Customize → Connectors**; if the
   sidebar has no Connectors entry, look under Customize before assuming your build lacks it.
3. Click **Add custom connector** at the bottom of the connector list.
4. Give it a name you will recognise in a tool call — `garden`, `notes`, `finances`. The name
   becomes the prefix on every tool, so `garden_query` reads better than `db_query`.
5. Paste the MCP URL into the URL field.
6. Leave any OAuth client ID and secret fields empty. This endpoint does not use them.
7. Click **Add**.

The connector should now appear in the list. If it shows an error state immediately, skip to
[Troubleshooting](#troubleshooting) — the usual cause is a truncated paste. The same seven steps,
with screenshots, are written up in
[the Claude setup walkthrough](https://freebase.cloud/how-to-connect-claude-to-postgresql).

## Turning it on in a conversation

Adding a connector does not enable it. This trips up nearly everyone once.

1. Start or open a conversation.
2. Click the **+** button next to the message composer.
3. Choose **Connectors**.
4. Switch on the one you just added.

You should see the connector listed as available for that chat. Now ask something that requires it
— *"list the tables in the garden database"* — and watch for the tool-call indicator. If Claude
answers from general knowledge without calling a tool, it is not enabled in that conversation.

This is per conversation by design. It keeps a database out of chats that have nothing to do with
it, and it means a connector you added months ago will not surface in unrelated work.

## What Claude can do once it is connected

Four tools, prefixed with the connector name. With a connector called `garden`:

| Tool | Purpose |
|---|---|
| `garden_query` | Runs a query in the engine's own language and returns the result |
| `garden_store` | Writes rows — a JSON array of objects, appended or replacing |
| `garden_list_tables` | Lists what exists, with columns, counts and saved descriptions |
| `garden_annotate_table` | Saves a description of a table so future chats understand it |

PostgreSQL connections also expose `pg_dump`, `pg_restore` and `pg_tables`; SQLite adds
`sqlite_master` and `sqlite_version`.

### An illustrative conversation

Written out to show the shape of the interaction. It is not a recording, and your data will differ.

> **You:** I've got twelve houseplants and I keep forgetting which ones I've watered. Set up
> somewhere to track it.
>
> **Claude:** *(calls `garden_list_tables`, finds nothing, then `garden_query` with DDL)*
> I've created two tables: `plants` — species, room, pot size, the watering interval in days — and
> `waterings`, one row per event with a note field. Tell me what you have and I'll fill in the
> plants.

> **You:** Monstera in the living room, fiddle leaf fig by the south window, four pothos cuttings in
> the kitchen, a very tired peace lily in the bathroom.
>
> **Claude:** *(calls `garden_store`)* Seven plants recorded — I split the pothos into four rows so
> you can track them separately. Default intervals: monstera 7 days, fig 10, pothos 6, peace lily 4,
> since it is the one that complains loudest. Adjust any of those and I'll update them.

> **Three weeks later, a new conversation:**
> **You:** What needs watering?
>
> **Claude:** *(calls `garden_query`)* The peace lily is four days past due and the fig is two days
> past. The pothos cuttings are due tomorrow. The monstera was done Sunday.
>
> Worth noting: you have logged the peace lily eleven times in three weeks, which is roughly twice
> its stated interval. Either the interval is wrong or you are overwatering it — the note on the
> 14th says "leaves yellowing", which usually points at the latter.

The second conversation had no memory of the first. Everything it knew came out of two tables.

## The Free plan and the one-connector limit

Custom connectors work on Free, Pro, Max, Team and Enterprise. **On the Free plan you can have one
custom connector at a time.** If you already have one configured, adding this means removing that.

The practical workaround is to make the one connector count. A single PostgreSQL connection can
hold as many tables as you like — a plant log, a reading list and a budget can share
[one database](https://freebase.cloud) without interfering. Naming the connector something general (`personal`, not `plants`) makes that
less strange to read in tool calls later.

## Team and Enterprise: setting it up once for everyone

Rather than walking each person through the steps above, an owner or admin can add the connector at
the organisation level from the admin settings, so it appears for members without individual setup.
Members still enable it per conversation with the **+** button.

Two things worth deciding before you do that:

- **Which database.** An org-wide connector is shared write access. Point it at something curated —
  a reference dataset, a shared scratch instance — rather than anything with a single authoritative
  copy.
- **Who rotates the token.** It is a URL in a settings field with no expiry attached. Someone should
  own it.

## Troubleshooting

**The connector is added but Claude says it has no database tools.**
It is almost certainly not enabled in that conversation. **+** → **Connectors** → toggle it on. This
is per chat, not global.

**There is no "Connectors" item in Settings.**
Check under **Customize** — newer builds moved it there. If it is genuinely absent, update the app;
custom connector support is not in the oldest desktop builds.

**"Failed to connect" or the connector shows an error badge.**
Work through it in this order:

1. Re-copy the URL. A truncated token is the most common cause and it looks identical at a glance.
2. Open the URL's parent service in a browser to confirm you are online and not behind a proxy that
   blocks it.
3. Run `examples/check_connector.sh` — it performs the MCP handshake with curl and prints the tool
   list. If that works and Desktop still fails, the problem is in the app, not the endpoint.
4. Remove and re-add the connector. Desktop caches connector state per entry.

**Claude sees the tools but every call returns an error.**
Usually the token was revoked or regenerated [on the service side](https://freebase.cloud), leaving
a stale URL in Desktop. Issue a fresh token and update the connector.

**Tool calls succeed but the answers are wrong about my schema.**
Ask it to call `list_tables` explicitly, then use `annotate_table` to record what the columns mean.
Annotations persist server-side and are returned on every reconnect, so you only write them once.

**I pasted the URL into `claude_desktop_config.json` and nothing happened.**
That file does not support remote HTTP servers. See the next section.

**Everything works on my machine but not my colleague's.**
Connectors are per account, not per device. They need to add it themselves, or an admin needs to add
it org-wide.

## If you need a config file

`claude_desktop_config.json` only knows how to launch local processes over stdio. There is no URL
field in it that works for a remote MCP server, and adding one has no effect.

Where you genuinely need a file — a managed machine, a scripted setup, an environment where you
cannot click through the UI — bridge stdio to HTTP with `mcp-remote`. A working sample is in
[`examples/claude_desktop_config.json`](examples/claude_desktop_config.json). It requires Node,
`mcp-remote`'s own documentation calls it experimental, and it puts an extra process between Claude
and the database. The Connectors UI is the supported path; this is the fallback.

## In this repository

```
examples/claude_desktop_config.json   the mcp-remote fallback, annotated
examples/check_connector.sh           handshake with curl, print the tools, diagnose failures
examples/plant_care.py                seeds and queries the plant-care schema over MCP
examples/README.md                    how to run them
```

`check_connector.sh` is the one to keep. When Desktop is unhappy, it answers the only question that
matters first: is the endpoint fine and the client broken, or the other way round.

## Questions people ask

**Does Claude keep a copy of my data?**
It sees whatever a tool call returns, in that conversation's context. The database is the only place
the data lives.

**Can I use the same database from Claude Code, or from a script?**
Yes. The same URL works in Claude Code via `claude mcp add --transport http`, and PostgreSQL, Redis
and MongoDB additionally accept ordinary client connections. Nothing about the data is
Claude-specific.

**Is the free tier enough?**
For development, prototyping and small production workloads, yes — that is what it is scoped for.
This repo makes no claims about quotas, backups or uptime; check the dashboard for what applies.

**Can I stop Claude writing to it?**
Not through a switch. Approve write calls when prompted, and keep a separate connection for anything
you would not want changed.

**What is MCP, briefly?**
An open protocol for connecting models to tools and data. Current spec revision 2026-07-28, two
transports: stdio for local processes, Streamable HTTP for remote ones like this. The older
HTTP+SSE transport is deprecated.

## Links

- [freebase.cloud](https://freebase.cloud)
- [Free PostgreSQL instance](https://freebase.cloud/free-postgresql-cloud-instance) ·
  [MongoDB](https://freebase.cloud/free-mongodb-cloud-instance) ·
  [Redis](https://freebase.cloud/free-redis-cloud-instance) ·
  [SQLite](https://freebase.cloud/free-sqlite-cloud-instance) ·
  [Neo4j](https://freebase.cloud/free-neo4j-cloud-instance)
- [Connecting Claude to PostgreSQL](https://freebase.cloud/how-to-connect-claude-to-postgresql) ·
  [to MongoDB](https://freebase.cloud/how-to-connect-claude-to-mongodb) ·
  [to Redis](https://freebase.cloud/how-to-connect-claude-to-redis)
- [Model Context Protocol](https://modelcontextprotocol.io)

Corrections welcome. Desktop's settings layout moves between releases and this document will drift;
a pull request naming the build you saw is more useful than a bug report.

MIT licensed.

freebase.cloud is an independent service and is not affiliated with Anthropic, PBC, MongoDB, Inc.,
Oracle Corporation, Redis Ltd., Elastic N.V., Neo4j, Inc., the Apache Software Foundation,
Amazon Web Services, Inc., ClickHouse, Inc., InfluxData, Inc., Timescale, Inc., Cockroach Labs,
Inc., the MariaDB Foundation or the PostgreSQL Global Development Group.
