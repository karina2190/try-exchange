import os
import time
import random
import logging
from datetime import datetime, timezone

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("try-worker")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "trydb")
DB_USER = os.getenv("DB_USER", "tryuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "trypassword")
INTERVAL_SECONDS = float(os.getenv("WORKER_INTERVAL_SECONDS", "2"))

DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"

    id = Column(Integer, primary_key=True, index=True)
    pair = Column(String(20), nullable=False, default="EUR/TRY")
    rate = Column(Float, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


def wait_for_db():
    while True:
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Connected to PostgreSQL and verified exchange_rates table.")
            return
        except Exception as e:
            logger.warning(f"Database not ready yet ({e}). Retrying in 3s...")
            time.sleep(3)


def get_initial_rate(db) -> float:
    latest = (
        db.query(ExchangeRate)
        .order_by(ExchangeRate.created_at.desc())
        .first()
    )
    if latest:
        return latest.rate

    initial_rate = 36.50
    db.add(ExchangeRate(pair="EUR/TRY", rate=initial_rate))
    db.commit()
    logger.info(f"Seeded initial EUR/TRY rate: {initial_rate:.4f}")
    return initial_rate


def run_worker():
    wait_for_db()
    logger.info(f"Starting TRY rate generator loop (interval: {INTERVAL_SECONDS}s)")

    with SessionLocal() as db:
        current_rate = get_initial_rate(db)

    while True:
        try:
            pct_change = random.gauss(0.0002, 0.0025)
            current_rate = max(10.0, round(current_rate * (1 + pct_change), 4))

            with SessionLocal() as db:
                db.add(ExchangeRate(pair="EUR/TRY", rate=current_rate))
                db.commit()

            logger.info(f"Published new EUR/TRY rate: {current_rate:.4f}")
        except Exception as e:
            logger.error(f"Failed to write rate to database: {e}")

        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    run_worker()