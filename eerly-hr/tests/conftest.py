import pytest
from sqlalchemy import event
from app.database.session.session import engine, SessionLocal


@pytest.fixture(autouse=True)
def db_transaction():
    """Wraps every test in a database transaction that is rolled back on teardown.

    How it works:
    1. Opens a raw connection from the engine and begins a transaction.
    2. Reconfigures SessionLocal to bind to this connection, so every
       ``with SessionLocal() as db:`` inside test code AND inside service stubs
       all share the same underlying connection (and thus the same outer
       transaction).
    3. Installs an ``after_transaction_end`` event listener that automatically
       re-opens a nested SAVEPOINT whenever a session commits or rolls back.
       This prevents ``db.commit()`` calls inside stubs from actually
       committing to the database — they commit to a savepoint instead.
    4. On teardown, rolls back the outer transaction, closes the connection,
       and rebinds SessionLocal to the engine.
    """
    # 1. Get a raw DBAPI connection and begin a non-ORM transaction
    connection = engine.connect()
    transaction = connection.begin()

    # 2. Bind all new sessions to this connection
    SessionLocal.configure(bind=connection)

    # 3. Install an event listener: whenever a Session's transaction ends
    #    (commit or rollback), immediately start a new SAVEPOINT so the
    #    outer transaction is never actually committed.
    @event.listens_for(SessionLocal, "after_transaction_end")
    def restart_savepoint(session, trans):
        """Keep a savepoint active so that session.commit() never reaches
        the real connection-level transaction."""
        if trans.nested and not trans._parent.nested:
            # We're ending a SAVEPOINT and the parent is the root —
            # open a fresh SAVEPOINT so the next commit is also captured.
            session.expire_all()
            session.begin_nested()

    yield connection

    # 4. Teardown: roll back everything, remove the listener, rebind
    if transaction.is_active:
        transaction.rollback()
    connection.close()

    # Remove our event listener so it doesn't leak across tests
    event.remove(SessionLocal, "after_transaction_end", restart_savepoint)

    # Restore the original engine binding
    SessionLocal.configure(bind=engine)
