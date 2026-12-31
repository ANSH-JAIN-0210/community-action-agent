"""One-time migration during the Render release. Run after destination schema creation."""

import psycopg
from psycopg import sql

TABLES = ("accounts", "sessions", "cases", "model", "activity", "quotas")


def read_rows(connection, table):
    query = sql.SQL("SELECT * FROM {} ORDER BY 1,2").format(sql.Identifier(table))
    return connection.execute(query).fetchall()


def transfer(source_url, destination_url):
    with psycopg.connect(destination_url, connect_timeout=12) as target:
        target.execute("SELECT pg_advisory_xact_lock(763813)")
        target.execute(
            "CREATE TABLE IF NOT EXISTS cutover (completed timestamptz PRIMARY KEY)"
        )
        if target.execute("SELECT 1 FROM cutover").fetchone():
            return
        if (
            any(read_rows(target, t) for t in TABLES if t != "model")
            or target.execute("SELECT 1 FROM model WHERE samples>0").fetchone()
        ):
            raise RuntimeError("Destination is already in use")
        with psycopg.connect(source_url, connect_timeout=12) as source:
            source.execute("SET LOCAL lock_timeout='20s'")
            source.execute(
                "LOCK cases,accounts,sessions,activity,quotas,model IN SHARE ROW EXCLUSIVE MODE"
            )
            target.execute("ALTER TABLE cases DISABLE TRIGGER case_events")
            target.execute("DELETE FROM model")
            for table in TABLES:
                rows = read_rows(source, table)
                if rows:
                    query = sql.SQL(
                        "INSERT INTO {} OVERRIDING SYSTEM VALUE VALUES ({})"
                    ).format(
                        sql.Identifier(table),
                        sql.SQL(",").join(sql.Placeholder() for _ in rows[0]),
                    )
                    target.cursor().executemany(query, rows)
                if read_rows(target, table) != rows:
                    raise RuntimeError("Verification failed for " + table)
                print("Verified", table, len(rows), flush=True)
            for table, column in (("cases", "id"), ("activity", "event_id")):
                target.execute(
                    sql.SQL(
                        "SELECT setval(pg_get_serial_sequence(%s,%s),COALESCE(MAX({}),0)+1,false) FROM {}"
                    ).format(sql.Identifier(column), sql.Identifier(table)),
                    (table, column),
                )
            target.execute("ALTER TABLE cases ENABLE TRIGGER case_events")
            target.execute("INSERT INTO cutover VALUES(now())")
            source.execute("""CREATE OR REPLACE FUNCTION freeze_migrated_source() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'Database moved'; END $$""")
            for table in TABLES:
                source.execute(
                    sql.SQL(
                        "CREATE OR REPLACE TRIGGER migrated BEFORE INSERT OR UPDATE OR DELETE ON {} FOR EACH STATEMENT EXECUTE FUNCTION freeze_migrated_source()"
                    ).format(sql.Identifier(table))
                )
            target.commit()
