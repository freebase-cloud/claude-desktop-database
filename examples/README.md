# Examples

Three files: one config sample, one diagnostic, one thing to actually look at once the connector
works.

```bash
export FREEBASE_MCP_URL="https://freebase.cloud/api/mcp/YOUR_TOKEN"
export FREEBASE_CONN="garden"        # the name you gave the connector in Desktop
```

The connector name matters. Desktop prefixes every tool with it, so if you called the connector
`garden`, the tools are `garden_query`, `garden_store`, `garden_list_tables` and
`garden_annotate_table`, and `plant_care.py` needs `FREEBASE_CONN=garden` to match.

## check_connector.sh

Run this the moment Desktop shows a connector error.

```bash
chmod +x check_connector.sh
./check_connector.sh
# or
./check_connector.sh https://freebase.cloud/api/mcp/YOUR_TOKEN
```

Three checks, in order: does the URL have the right shape, does the endpoint answer an MCP
`initialize`, and does `tools/list` come back with tools. Each failure prints what to do about it —
a 401 means reissue the token, a truncated token means re-copy the URL, and everything passing means
the endpoint is healthy and the problem is on the app side.

Only `curl` is required. With `jq` installed the tool listing is easier to read.

## claude_desktop_config.json

The `mcp-remote` fallback, ready to adapt. Merge the `mcpServers` block into your existing file
rather than overwriting it — you probably already have local servers declared there.

Where the file lives:

| Platform | Path |
|---|---|
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |

Restart Desktop after editing, and read the caveats in the main README first. This route exists for
managed or scripted setups; if you can click through Settings → Connectors, do that instead. It is
supported, it needs no Node, and it has fewer moving parts to go wrong.

## plant_care.py

Builds the houseplant schema over MCP so there is real data waiting the first time you ask Claude
about it.

```bash
python3 plant_care.py setup     # create tables, save annotations
python3 plant_care.py seed      # twelve plants, three weeks of watering history
python3 plant_care.py tables    # exactly what Claude sees on its first call
python3 plant_care.py due       # last watering per plant
python3 plant_care.py raw "SELECT room, COUNT(*) FROM plants GROUP BY room"
```

Standard library only. It assumes a SQL engine on the connection — PostgreSQL and SQLite both work
as written.

The `setup` step is the interesting one. Along with the tables it saves two annotations: that
`plants` holds one row per individual plant rather than per species, and that `waterings` is
append-only. Those descriptions come back on every reconnect, which is why a conversation three
weeks later still knows that four pothos cuttings are four separate plants.

The seed data waters the peace lily roughly twice as often as its stated interval, and leaves a
"leaves yellowing" note in the middle of that run. Ask Claude what it makes of the peace lily and
see whether it connects the two.

## Prompts worth trying after seeding

- *"What's in the garden database? Summarise the tables."*
- *"Which plants are overdue, and by how many days?"*
- *"Is anything getting watered more often than its interval suggests?"*
- *"I moved the calathea to the bathroom. Update it, and tell me whether the interval should change."*
- *"Add a light_level column with values low, medium and bright, and set sensible values from what
  you know about these species. Ask me before you guess on anything ambiguous."*
