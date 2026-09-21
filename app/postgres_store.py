"""One JSON table for the temporary competition host's records and budget."""
import json
import math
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

    def _ordered_artifacts(self, db, run_id):
        db.execute("SELECT pg_advisory_xact_lock(500006)")
        prefix = self._key(self._run_dir(run_id) / "artifacts") + "/"
        documents = [row[0] for row in db.execute("SELECT payload FROM nexus_documents WHERE left(key,%s)=%s ORDER BY key",
                                                (len(prefix), prefix)).fetchall()]
        key = self._key(self._run_dir(run_id) / "artifact-order.json")
        row = db.execute("SELECT payload FROM nexus_documents WHERE key=%s", (key,)).fetchone()
        order = self._artifact_order(run_id, documents, row[0] if row else None)
        return documents, order, key

    def save_artifact(self, run_id, artifact_id, document):
        self._id(artifact_id)
        with connection() as db:
            _, order, index_key = self._ordered_artifacts(db, run_id)
            if artifact_id not in order:
                order.append(artifact_id)
            key = self._key(self._run_dir(run_id) / "artifacts" / (artifact_id + ".json"))
            for name, value in ((index_key, {"ids": order}), (key, document)):
                db.execute("INSERT INTO nexus_documents VALUES (%s,%s::jsonb) ON CONFLICT(key) DO UPDATE SET payload=EXCLUDED.payload",
                           (name, json.dumps(value)))

    def load_artifacts(self, run_id):
        with connection() as db:
            documents, order, _ = self._ordered_artifacts(db, run_id)
            by_id = {item["artifact_id"]: item for item in documents}
            return [by_id[identifier] for identifier in order]


def budget_transaction(edit):
    with connection() as db:
        # Lock survives concurrent workers; rollback never refunds an earlier reservation.
        db.execute("SELECT pg_advisory_xact_lock(500005)")
        row = db.execute("SELECT payload FROM nexus_documents WHERE key='model-budget'").fetchone()
        if row is None:
            # Mandatory imported local spend prevents a fresh host from resetting this task's budget.
            prior = float(os.environ["NEXUS_PRIOR_SPEND_CNY"])
            if not math.isfinite(prior) or prior < 0:
                raise ValueError("Invalid imported spend")
            value = {"entries": [{"agent_id": "LOCAL", "status": "IMPORTED", "charged_upper_cny": prior}]}
        else:
            value = row[0]
        result = edit(value)
        db.execute("INSERT INTO nexus_documents VALUES ('model-budget',%s::jsonb) ON CONFLICT(key) DO UPDATE SET payload=EXCLUDED.payload",
                   (json.dumps(value),))
        return result


def read_budget():
    """Read without creating/resetting the shared monetary ledger."""
    with connection() as db:
        row = db.execute("SELECT payload FROM nexus_documents WHERE key='model-budget'").fetchone()
    if row is not None:
        return row[0]
    prior = float(os.environ["NEXUS_PRIOR_SPEND_CNY"])
    if not math.isfinite(prior) or prior < 0:
        raise ValueError("Invalid imported spend")
    return {"entries": [{"status": "IMPORTED", "charged_upper_cny": prior}]}


def export_run(store, run_id, destination):
    """Immutable evaluation evidence can be audited with the existing file auditor."""
    prefix = "runs/" + store._id(run_id) + "/"
    with connection() as db:
        rows = db.execute("SELECT key,payload FROM nexus_documents WHERE left(key,%s)=%s ORDER BY key",
                          (len(prefix), prefix)).fetchall()
    for key, payload in rows:
        path = destination / key
        if path.exists():
            raise FileExistsError("Evidence export already exists")
        JsonRunStore._write(path, payload)
