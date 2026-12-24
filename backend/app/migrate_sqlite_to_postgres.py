import argparse
import json
import os
from collections import OrderedDict

from sqlalchemy import MetaData, create_engine, func, inspect, select, text

from app.database import Base
from app import models  # noqa: F401


def migrate(source_url: str, target_url: str) -> dict[str, int]:
    if not source_url.startswith("sqlite:"):
        raise SystemExit("Source URL must be SQLite")
    if not target_url.startswith(("postgresql:", "postgresql+psycopg:")):
        raise SystemExit("Target URL must be PostgreSQL")

    source = create_engine(source_url)
    target = create_engine(target_url)
    Base.metadata.create_all(target)
    source_meta = MetaData()
    source_meta.reflect(source)

    existing_source = set(inspect(source).get_table_names())
    report: OrderedDict[str, int] = OrderedDict()
    with target.begin() as target_conn:
        nonempty = []
        for table in Base.metadata.sorted_tables:
            count = target_conn.execute(select(func.count()).select_from(table)).scalar_one()
            if count:
                nonempty.append(f"{table.name}={count}")
        if nonempty:
            raise SystemExit("Target database is not empty: " + ", ".join(nonempty))

    with source.connect() as source_conn, target.begin() as target_conn:
        for target_table in Base.metadata.sorted_tables:
            if target_table.name not in existing_source:
                report[target_table.name] = 0
                continue
            source_table = source_meta.tables[target_table.name]
            common_columns = [column.name for column in target_table.columns if column.name in source_table.c]
            rows = source_conn.execute(select(*(source_table.c[name] for name in common_columns))).mappings()
            count = 0
            chunk = []
            for row in rows:
                chunk.append({name: row[name] for name in common_columns})
                if len(chunk) >= 500:
                    target_conn.execute(target_table.insert(), chunk)
                    count += len(chunk)
                    chunk = []
            if chunk:
                target_conn.execute(target_table.insert(), chunk)
                count += len(chunk)
            report[target_table.name] = count

        for table in Base.metadata.sorted_tables:
            if "id" not in table.c:
                continue
            target_conn.execute(
                text(
                    "SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                    "COALESCE((SELECT MAX(id) FROM \"" + table.name + "\"), 1), "
                    "COALESCE((SELECT MAX(id) FROM \"" + table.name + "\"), 0) > 0)"
                ),
                {"table_name": table.name},
            )

    with target.connect() as target_conn:
        for table_name, expected in report.items():
            table = Base.metadata.tables[table_name]
            actual = target_conn.execute(select(func.count()).select_from(table)).scalar_one()
            if actual != expected:
                raise RuntimeError(f"Count mismatch for {table_name}: expected {expected}, got {actual}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy a hematology SQLite database into an empty PostgreSQL database.")
    parser.add_argument("--source", required=True, help="Example: sqlite:////app/data/app.db")
    parser.add_argument("--target", default=os.getenv("DATABASE_URL"), help="PostgreSQL SQLAlchemy URL; defaults to DATABASE_URL")
    args = parser.parse_args()
    if not args.target:
        raise SystemExit("Provide --target or DATABASE_URL")
    report = migrate(args.source, args.target)
    print(json.dumps({"status": "ok", "tables": report, "total_rows": sum(report.values())}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
