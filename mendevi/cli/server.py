# Copyright (C) 2027 Robin Richard and Thomas Maugey and Anne-Cecile Orgerie
# SPDX-License-Identifier: GPL-3.0-or-later

"""Server to feed colaborative dataset."""

import contextlib
import datetime as dt
import http.server
import sqlite3

import click
from flufl.lock import Lock, NotLockedError
lazy import orjson
lazy from context_verbose import Printer

from mendevi.utils import from_jsonisable

from .parse import parse_videos_database

DEFAULT_NAME = "127.0.0.1"
DEFAUL_PORT = 8000


def _insert_update(
    cursor: sqlite3.Cursor, line: dict, tab: str, keys: tuple[str],
) -> tuple[bool, set[str]]:
    """Set or update the tab of the cursor with the new line.

    Returns
    -------
    is_new : boolean
        True if the line has juste been created, False if it was already existing.
    fields : set[str]
        The name of the fields that have changed.

    """
    # preparation
    line = {k: v for k, v in line.items() if v is not None}
    ids = tuple(line.pop(k) for k in keys)
    line_keys = tuple(line)  # frozen the order
    line_values = tuple(line[k] for k in line_keys)

    # request sql
    old = cursor.execute(
        f"SELECT * FROM {tab} WHERE {' AND '.join(f'{k}=?' for k in keys)}", ids,
    ).fetchone()  # if the line is new, returns None
    new = dict(cursor.execute(
        (
            f"INSERT INTO {tab} ({', '.join(keys + line_keys)}) "
            f"VALUES ({', '.join('?'*len(keys + line_keys))}) "
            f"ON CONFLICT({', '.join(keys)}) "
            f"DO UPDATE SET {', '.join(f'{k}=?' for k in line_keys)}"
            "RETURNING *"
        ),
        ids + line_values + line_values,
    ).fetchone())

    # comparison
    if old is None:
        is_new = True
        old = {}
    else:
        is_new = False
        old = dict(old)
    fields = {nk for nk, nv in new.items() if old.get(nk) != nv}
    return is_new, fields


class Handler(http.server.BaseHTTPRequestHandler):
    """Process one request."""

    timeout = 600  # 10 minutes
    database = None

    def do_POST(self) -> None:
        """Inject the sql line into the database."""
        length = int(self.headers.get("Content-Length", 0))
        data = from_jsonisable(orjson.loads(self.rfile.read(length)))
        tab, line = data["table"], data["line"]

        # write sql
        with (
            contextlib.suppress(NotLockedError),
            Lock(str(self.database.with_suffix(".lock")), lifetime=dt.timedelta(seconds=600)),
            sqlite3.connect(self.database) as conn,
        ):
            conn.row_factory = sqlite3.Row
            is_new, fields = _insert_update(
                conn.cursor(), line, tab, {"t_vid_video": ("vid_id",)}.get(tab, ()),
            )

        # send result
        reply = orjson.dumps({"is_new": is_new, "fields": sorted(fields)})
        self.send_response(http.server.HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


class Server(http.server.ThreadingHTTPServer):
    """Change the default setting of the server."""

    request_queue_size = 64
    daemon_threads = True


@click.command
@click.option("-d", "--database", type=click.Path(), help="The database path.")
@click.option("-n", "--name", type=str, default=DEFAULT_NAME, help="The server name.")
@click.option("-p", "--port", type=int, default=DEFAUL_PORT, help="The server port.")
def main(database: str | None = None, name: str = DEFAULT_NAME, port: int = DEFAUL_PORT) -> None:
    """Activate the server that collect data."""
    with Printer("Start server...") as prt:
        _, database = parse_videos_database(prt, (), database)
        prt.print(f"name      : {name}")
        prt.print(f"port      : {port}")

        handler = type("Handler", (Handler,), {"database": database})
        with Server((name, port), handler) as httpd:
            prt.print("the server is listening")
            httpd.serve_forever()
