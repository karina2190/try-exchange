import os
import time
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import text
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

from app.db import init_db, get_db, ExchangeRate, Order
from app.metrics import (
    HTTP_REQUESTS_TOTAL,
    ORDER_PROCESSING_DURATION,
    ORDERS_PLACED_TOTAL,
    CURRENT_TRY_RATE,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("try-api")

APP_VERSION = os.getenv("APP_VERSION", "v1.0.0")
ARTIFICIAL_LATENCY_MS = int(os.getenv("ARTIFICIAL_LATENCY_MS", "0"))
db_initialized = False

@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_initialized
    logger.info(f"Starting try-api {APP_VERSION} (artificial latency: {ARTIFICIAL_LATENCY_MS}ms)")
    try:
        init_db()
        db_initialized = True
        logger.info("Database tables verified/created successfully.")
    except Exception as e:
        logger.error(f"Database init warning (will retry on readiness): {e}")
    yield

app = FastAPI(title="TRY Exchange API", version=APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def count_requests(request: Request, call_next):
    response = await call_next(request)
    if request.url.path != "/metrics":
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            endpoint=request.url.path,
            status=str(response.status_code),
        ).inc()
    return response

class OrderCreate(BaseModel):
    order_type: Literal["BUY", "SELL"]
    amount: float = Field(..., gt=0, description="Amount in EUR")

@app.get("/health/live")
def liveness():
    return {"status": "alive", "version": APP_VERSION}

@app.get("/health/ready")
def readiness(db: Session = Depends(get_db)):
    global db_initialized
    try:
        db.execute(text("SELECT 1"))
        if not db_initialized:
            init_db()
            db_initialized = True
            logger.info("Database tables initialized during readiness check.")
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        raise HTTPException(status_code=503, detail="Database not ready")

@app.get("/api/version")
def get_version():
    return {
        "version": APP_VERSION,
        "artificial_latency_ms": ARTIFICIAL_LATENCY_MS,
    }

@app.get("/api/rates/live")
def get_live_rates(limit: int = 50, db: Session = Depends(get_db)):
    rates = (
        db.query(ExchangeRate)
        .order_by(ExchangeRate.created_at.desc())
        .limit(limit)
        .all()
    )
    rates.reverse()  

    if rates:
        CURRENT_TRY_RATE.set(rates[-1].rate)

    return [
        {
            "id": r.id,
            "pair": r.pair,
            "rate": round(r.rate, 4),
            "created_at": r.created_at.isoformat(),
        }
        for r in rates
    ]

@app.get("/api/orders")
def get_orders(limit: int = 50, db: Session = Depends(get_db)):
    orders = (
        db.query(Order)
        .order_by(Order.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": o.id,
            "order_type": o.order_type,
            "amount": o.amount,
            "rate_at_execution": round(o.rate_at_execution, 4),
            "total_try": round(o.total_try, 2),
            "created_at": o.created_at.isoformat(),
        }
        for o in orders
    ]

@app.post("/api/orders", status_code=201)
async def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    start_time = time.perf_counter()

    if ARTIFICIAL_LATENCY_MS > 0:
        logger.warning(
            f"Market crisis simulation active: injecting {ARTIFICIAL_LATENCY_MS}ms artificial latency"
        )
        await asyncio.sleep(ARTIFICIAL_LATENCY_MS / 1000.0)

    latest_rate = (
        db.query(ExchangeRate)
        .order_by(ExchangeRate.created_at.desc())
        .first()
    )
    rate_value = latest_rate.rate if latest_rate else 36.50
    CURRENT_TRY_RATE.set(rate_value)

    total_try = payload.amount * rate_value
    new_order = Order(
        order_type=payload.order_type,
        amount=payload.amount,
        rate_at_execution=rate_value,
        total_try=total_try,
    )
    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    duration = time.perf_counter() - start_time
    ORDER_PROCESSING_DURATION.observe(duration)
    ORDERS_PLACED_TOTAL.labels(order_type=payload.order_type).inc()

    logger.info(
        f"Order #{new_order.id} placed: {new_order.order_type} {new_order.amount} EUR "
        f"@ {rate_value:.4f} TRY (processed in {duration * 1000:.1f}ms)"
    )

    return {
        "id": new_order.id,
        "order_type": new_order.order_type,
        "amount": new_order.amount,
        "rate_at_execution": round(new_order.rate_at_execution, 4),
        "total_try": round(new_order.total_try, 2),
        "created_at": new_order.created_at.isoformat(),
    }

@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)