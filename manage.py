#!/usr/bin/env python3
"""Керування ключами API з консолі сервера.

    python manage.py create-key "Ім'я" [--limit 60]   створити ключ (показується один раз)
    python manage.py list-keys                         список ключів (без самих ключів)
    python manage.py revoke-key ID                     відкликати ключ
"""
import argparse

from bookshelf import db
from bookshelf.auth import create_key


def main() -> None:
    p = argparse.ArgumentParser(description="Bookshelf API: ключі")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-key")
    c.add_argument("name")
    c.add_argument("--limit", type=int, default=None, help="запитів за хвилину")
    sub.add_parser("list-keys")
    r = sub.add_parser("revoke-key")
    r.add_argument("id", type=int)
    args = p.parse_args()

    db.init_db()
    conn = db.connect()
    if args.cmd == "create-key":
        key_id, raw = create_key(conn, args.name, args.limit)
        print(f"id={key_id}\nkey={raw}\nЗбережіть ключ зараз: у базі лишається тільки його хеш.")
    elif args.cmd == "list-keys":
        for row in conn.execute("SELECT id, name, prefix, rate_limit, created_at, revoked_at FROM api_keys"):
            state = f"revoked {row['revoked_at']}" if row["revoked_at"] else "active"
            print(f"{row['id']:>3}  {row['prefix']}…  {row['rate_limit']:>4}/min  {row['created_at']}  {state}  {row['name']}")
    elif args.cmd == "revoke-key":
        n = conn.execute("UPDATE api_keys SET revoked_at = datetime('now') WHERE id = ? AND revoked_at IS NULL",
                         (args.id,)).rowcount
        conn.commit()
        print("відкликано" if n else "ключ не знайдено або вже відкликано")


if __name__ == "__main__":
    main()
