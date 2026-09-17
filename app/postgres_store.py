"""One JSON table for the temporary competition host's records and budget."""
import json
import os

from app.store import JsonRunStore, StoreError


def connection():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10)


def initialize():
    with connection() as db:
        db.execute("CREATE TABLE IF NOT EXISTS nexus_documents (key TEXT PRIMARY KEY, payload JSONB NOT NULL)")


class PostgresRunStore(JsonRunStore):
    def __init__(self, root):
        super().__init__(root)
        initialize()

    def _key(self, path):
        return str(path.relative_to(self.root))

    def _write(self, path, document):
        with connection() as db:
            db.execute("INSERT INTO nexus_documents VALUES (%s,%s::jsonb) ON CONFLICT(key) DO UPDATE SET payload=EXCLUDED.payload",
                       (self._key(path), json.dumps(document)))

    def _read(self, path):
        with connection() as db:
            row = db.execute("SELECT payload FROM nexus_documents WHERE key=%s", (self._key(path),)).fetchone()
        if row is None:
            raise StoreError("Record not found")
        return row[0]

    def load_artifacts(self, run_id):
        prefix = self._key(self._run_dir(run_id) / "artifacts") + "/"
        with connection() as db:
            return [row[0] for row in db.execute("SELECT payload FROM nexus_documents WHERE left(key,%s)=%s ORDER BY key",
                                                (len(prefix), prefix)).fetchall()]


def budget_transaction(edit):
    with connection() as db:
        # Lock survives concurrent workers; rollback never refunds an earlier reservation.
        db.execute("SELECT pg_advisory_xact_lock(500005)")
        row = db.execute("SELECT payload FROM nexus_documents WHERE key='model-budget'").fetchone()
        if row is None:
            # Mandatory imported local spend prevents a fresh host from resetting this task's budget.
            prior = float(os.environ["NEXUS_PRIOR_SPEND_CNY"])
            if not 0 <= prior <= 4.5:
                raise ValueError("Invalid imported spend")
            value = {"entries": [{"agent_id": "LOCAL", "status": "IMPORTED", "charged_upper_cny": prior}]}
        else:
            value = row[0]
        result = edit(value)
        db.execute("INSERT INTO nexus_documents VALUES ('model-budget',%s::jsonb) ON CONFLICT(key) DO UPDATE SET payload=EXCLUDED.payload",
                   (json.dumps(value),))
        return result
