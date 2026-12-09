import time
from .db import database, patients, rows, transaction
from .memory import claim, finish


def drain(engine, patient):
    while True:
        with transaction(engine, patient) as conn:
            lease = claim(conn, patient)
        if lease is None:
            return
        with transaction(engine, patient) as conn:
            finish(conn, patient, *lease)


def serve():
    engine = database()
    while True:
        with engine.connect() as conn:
            identities = [r["id"] for r in rows(conn, patients)]
        for patient in identities:
            drain(engine, patient)
        time.sleep(1)


if __name__ == "__main__":
    serve()
