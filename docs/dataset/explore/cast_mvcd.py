#!/usr/bin/env python

"""Inject the original MVCD athena into a sqlite3 mendevi dataset."""

import sqlite3

from mendevi.database.create import create_database

DATABASE = "athena_mvcd.db"


def fill_t_env_environment(conn):
    """Fill the table 't_env_environment'."""
    pass


if __name__ == "__main__":
    sql_dataset = create_database(DATABASE)
    with sqlite3.connect(DATABASE) as conn:
        conn.row_factory = sqlite3.Row
        fill_t_env_environment(conn)
