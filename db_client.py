"""Cloud SQL connection pool, using the Cloud SQL Python Connector so the
app never needs a manually-managed cloud-sql-proxy process or a public IP -
the connector talks to the instance's private IP directly, authenticating
via the caller's IAM identity. Replaces supabase_client.py.

Every caller treats a missing/failed pool as "not configured" and falls
back to local, $0-cost behavior - same contract the Supabase client had.
"""

import logging
import os

logger = logging.getLogger(__name__)

_pool = None
_attempted = False


def _build_pool():
    import sqlalchemy
    from google.cloud.sql.connector import Connector, IPTypes

    instance_connection_name = os.environ.get("INSTANCE_CONNECTION_NAME")
    db_user = os.environ.get("DB_USER", "app_user")
    db_pass = os.environ.get("DB_PASSWORD")
    db_name = os.environ.get("DB_NAME", "smg_hr")
    if not instance_connection_name or not db_pass:
        return None

    connector = Connector()

    # PRIVATE in production (Cloud Run, via the VPC connector). Cloud Shell
    # and your laptop aren't inside the VPC, so for ad-hoc local testing
    # (before Cloud Run exists) set DB_IP_TYPE=PUBLIC and temporarily
    # re-enable the instance's public IP, same as the one-off admin work
    # earlier in this setup.
    ip_type = IPTypes.PUBLIC if os.environ.get("DB_IP_TYPE") == "PUBLIC" else IPTypes.PRIVATE

    def getconn():
        return connector.connect(
            instance_connection_name,
            "pg8000",
            user=db_user,
            password=db_pass,
            db=db_name,
            ip_type=ip_type,
        )

    return sqlalchemy.create_engine(
        "postgresql+pg8000://",
        creator=getconn,
        pool_size=5,
        max_overflow=2,
        pool_pre_ping=True,
    )


def get_pool():
    """Return a SQLAlchemy engine backed by the Cloud SQL Connector, or None
    if DB env vars aren't configured. Use it as `with get_pool().connect() as conn: ...`"""
    global _pool, _attempted
    if _attempted:
        return _pool
    _attempted = True
    try:
        _pool = _build_pool()
    except Exception:
        logger.exception("Failed to create Cloud SQL connection pool; DB features disabled.")
        _pool = None
    return _pool
