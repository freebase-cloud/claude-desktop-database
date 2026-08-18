#!/usr/bin/env python3
# Requires a freebase.cloud connection. Create one free at https://freebase.cloud
"""plant_care.py - build the houseplant schema from the README, over MCP.

Written so you can set the database up before opening Claude Desktop, then ask it
questions about data that is already there. Useful for a first session: the model
has something real to look at instead of an empty database.

Assumes a SQL engine on the connection (PostgreSQL or SQLite are the easy picks).

    export FREEBASE_MCP_URL="https://freebase.cloud/api/mcp/YOUR_TOKEN"
    export FREEBASE_CONN="garden"          # the name you gave the connector

    python3 plant_care.py setup            # create tables and annotate them
    python3 plant_care.py seed             # twelve plants, three weeks of waterings
    python3 plant_care.py due              # what needs water
    python3 plant_care.py water "peace lily" --note "leaves yellowing"
    python3 plant_care.py tables           # whatever Claude would see first

No third-party packages.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

ENDPOINT = os.environ.get("FREEBASE_MCP_URL", "")
CONNECTION = os.environ.get("FREEBASE_CONN", "garden")
PROTOCOL = "2026-07-28"

SESSION = {"id": None, "counter": 0}


def send(method, params=None, notify=False):
    if not ENDPOINT:
        sys.exit("FREEBASE_MCP_URL is not set. Copy it from Settings -> MCP -> New Token.")

    body = {"jsonrpc": "2.0", "method": method}
    if not notify:
        SESSION["counter"] += 1
        body["id"] = SESSION["counter"]
    if params is not None:
        body["params"] = params

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTOCOL,
    }
    if SESSION["id"]:
        headers["Mcp-Session-Id"] = SESSION["id"]

    request = urllib.request.Request(
        ENDPOINT, data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            session = response.headers.get("Mcp-Session-Id")
            if session:
                SESSION["id"] = session
            text = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        sys.exit(f"HTTP {exc.code}. Run ./check_connector.sh to narrow it down.")
    except urllib.error.URLError as exc:
        sys.exit(f"Could not reach the endpoint: {exc.reason}")

    if notify or not text.strip():
        return None

    if text.lstrip().startswith("data:") or "\ndata:" in text:
        chunks = [
            line[5:].strip()
            for line in text.splitlines()
            if line.startswith("data:") and line[5:].strip() not in ("", "[DONE]")
        ]
        text = chunks[-1]

    reply = json.loads(text)
    if "error" in reply:
        sys.exit(f"{method}: {reply['error'].get('message')}")
    return reply.get("result", {})


def connect():
    send(
        "initialize",
        {
            "protocolVersion": PROTOCOL,
            "capabilities": {},
            "clientInfo": {"name": "plant_care", "version": "1.0.0"},
        },
    )
    send("notifications/initialized", notify=True)


def tool(name, arguments):
    result = send("tools/call", {"name": f"{CONNECTION}_{name}", "arguments": arguments})
    text = "\n".join(
        part.get("text", "")
        for part in result.get("content", [])
        if part.get("type") == "text"
    ).strip()
    if result.get("isError"):
        sys.exit(f"{CONNECTION}_{name} failed:\n{text}")
    return text


def sql(statement):
    return tool("query", {"query": statement})


DDL = [
    """
    CREATE TABLE IF NOT EXISTS plants (
        id            INTEGER PRIMARY KEY,
        name          TEXT NOT NULL,
        species       TEXT,
        room          TEXT,
        pot_cm        INTEGER,
        interval_days INTEGER NOT NULL DEFAULT 7,
        acquired_on   DATE,
        alive         INTEGER NOT NULL DEFAULT 1
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS waterings (
        id         INTEGER PRIMARY KEY,
        plant_id   INTEGER NOT NULL,
        watered_on DATE NOT NULL,
        amount_ml  INTEGER,
        note       TEXT
    )
    """,
]

ANNOTATIONS = {
    "plants": (
        "One row per individual plant, not per species - four pothos cuttings are four rows. "
        "interval_days is the intended gap between waterings, which is a starting guess and "
        "often wrong. alive is 0 for plants that died; keep the row for the history.",
        "id, name, species, room, pot_cm, interval_days, acquired_on, alive",
    ),
    "waterings": (
        "Append-only log, one row per watering event. Never update or delete rows here. "
        "A gap in the log means nobody recorded it, not that the plant went unwatered.",
        "id, plant_id, watered_on, amount_ml, note",
    ),
}

PLANTS = [
    ("monstera", "Monstera deliciosa", "living room", 30, 7),
    ("fiddle leaf fig", "Ficus lyrata", "living room", 35, 10),
    ("pothos 1", "Epipremnum aureum", "kitchen", 12, 6),
    ("pothos 2", "Epipremnum aureum", "kitchen", 12, 6),
    ("pothos 3", "Epipremnum aureum", "kitchen", 12, 6),
    ("pothos 4", "Epipremnum aureum", "kitchen", 12, 6),
    ("peace lily", "Spathiphyllum wallisii", "bathroom", 20, 4),
    ("snake plant", "Dracaena trifasciata", "hallway", 18, 21),
    ("zz plant", "Zamioculcas zamiifolia", "study", 22, 18),
    ("calathea", "Calathea orbifolia", "bedroom", 16, 5),
    ("string of pearls", "Curio rowleyanus", "kitchen", 14, 14),
    ("rubber plant", "Ficus elastica", "study", 28, 9),
]


def cmd_setup(_args):
    for statement in DDL:
        sql(statement)
    print("Tables created.")
    for table, (description, structure) in ANNOTATIONS.items():
        tool(
            "annotate_table",
            {"table": table, "description": description, "format": {"structure": structure}},
        )
        print(f"  annotated {table}")
    print("\nAnnotations persist server-side; every future conversation reads them on connect.")


def cmd_seed(_args):
    rows = [
        {
            "id": index,
            "name": name,
            "species": species,
            "room": room,
            "pot_cm": pot,
            "interval_days": interval,
            "acquired_on": str(date.today() - timedelta(days=120 + index * 9)),
            "alive": 1,
        }
        for index, (name, species, room, pot, interval) in enumerate(PLANTS, start=1)
    ]
    tool("store", {"table": "plants", "rows": rows, "mode": "replace"})
    print(f"Stored {len(rows)} plants.")

    # Three weeks of history. The peace lily gets watered far too often on purpose -
    # it gives the model something to notice.
    events, event_id = [], 1
    today = date.today()
    for plant in rows:
        interval = plant["interval_days"]
        cadence = 2 if plant["name"] == "peace lily" else interval
        offset = cadence
        while offset <= 21:
            events.append(
                {
                    "id": event_id,
                    "plant_id": plant["id"],
                    "watered_on": str(today - timedelta(days=offset)),
                    "amount_ml": 150 if plant["pot_cm"] < 20 else 400,
                    "note": "leaves yellowing" if plant["name"] == "peace lily" and offset == 7 else None,
                }
            )
            event_id += 1
            offset += cadence

    tool("store", {"table": "waterings", "rows": events, "mode": "replace"})
    print(f"Stored {len(events)} watering events across the last three weeks.")


def cmd_due(_args):
    print(sql(
        """
        SELECT p.name,
               p.room,
               p.interval_days,
               MAX(w.watered_on) AS last_watered,
               COUNT(w.id)       AS times_logged
          FROM plants p
          LEFT JOIN waterings w ON w.plant_id = p.id
         WHERE p.alive = 1
         GROUP BY p.id, p.name, p.room, p.interval_days
         ORDER BY last_watered
        """
    ))
    print(
        "\nCompare last_watered against interval_days. Asking Claude the same question "
        "gets you the arithmetic done and the outliers pointed out."
    )


def cmd_water(args):
    name = args.name.replace("'", "''")
    lookup = sql(f"SELECT id FROM plants WHERE name = '{name}'")
    if not lookup.strip():
        sys.exit(f"No plant called {args.name!r}. Run 'plant_care.py seed' or check the name.")
    print(lookup)
    print(
        "\nTake the id above and log it, for example:\n"
        f"  python3 plant_care.py raw \"INSERT INTO waterings (plant_id, watered_on, amount_ml, note) "
        f"VALUES (<id>, '{date.today()}', 250, '{args.note or ''}')\""
    )


def cmd_raw(args):
    print(sql(args.statement))


def cmd_tables(_args):
    print(tool("list_tables", {}))


def main():
    parser = argparse.ArgumentParser(description="Houseplant care log over MCP.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup", help="create and annotate the tables")
    sub.add_parser("seed", help="insert twelve plants and three weeks of waterings")
    sub.add_parser("due", help="last watering per plant")
    sub.add_parser("tables", help="what list_tables returns")

    water = sub.add_parser("water", help="look up a plant by name")
    water.add_argument("name")
    water.add_argument("--note", default=None)

    raw = sub.add_parser("raw", help="run one statement")
    raw.add_argument("statement")

    args = parser.parse_args()
    connect()
    {
        "setup": cmd_setup,
        "seed": cmd_seed,
        "due": cmd_due,
        "water": cmd_water,
        "raw": cmd_raw,
        "tables": cmd_tables,
    }[args.command](args)


if __name__ == "__main__":
    main()
