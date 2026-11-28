"""Measure full HTTP scoring latency and store it. Does not edit the numbers."""

from __future__ import annotations

import os
import platform
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://fraudpulse:fraudpulse@127.0.0.1:5432/fraudpulse")

from app.database.session import SessionLocal
from app.models.entities import LatencyBenchmark
from fraudpulse.paths import SIM_FEATURES_NPZ


def stats(samples: list[float], batch: int) -> dict:
    arr = np.asarray(samples, dtype=float)
    mean = float(arr.mean())
    return {
        "n": len(samples),
        "mean_ms": mean,
        "median_ms": float(np.median(arr)),
        "p95_ms": float(np.percentile(arr, 95)),
        "p99_ms": float(np.percentile(arr, 99)),
        "max_ms": float(arr.max()),
        "tps": float(batch / (mean / 1000.0)),
        "failure_rate": 0.0,
    }


def main() -> None:
    base = os.environ.get("FRAUDPULSE_URL", "http://127.0.0.1:8000")
    loaded = np.load(SIM_FEATURES_NPZ)
    times = np.asarray(loaded["time"], dtype=float)
    amounts = np.asarray(loaded["amount"], dtype=float)
    components = np.asarray(loaded["v"], dtype=float)
    client = httpx.Client(base_url=base, timeout=30)
    token = client.post("/api/v1/auth/login", json={"email": "ml@fraudpulse.local", "password": "demo-ml-pass"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    def payload(batch: int, stamp: int) -> dict:
        items = []
        for offset in range(batch):
            index = 120 + offset
            items.append(
                {
                    "external_id": f"http-{batch}-{stamp}-{offset}",
                    "amount": float(amounts[index]),
                    "dataset_time_seconds": float(times[index]),
                    "components": [float(value) for value in components[index]],
                }
            )
        return {"transactions": items}

    # Warm the process.
    client.post("/api/v1/transactions/score-batch", headers=headers, json=payload(10, 0))
    hardware = {"platform": platform.platform(), "python": platform.python_version(), "cpu_count": os.cpu_count()}
    db = SessionLocal()
    summary = []
    for batch in (1, 10, 50, 100):
        samples = []
        failures = 0
        for repeat in range(200):
            started = time.perf_counter()
            response = client.post("/api/v1/transactions/score-batch", headers=headers, json=payload(batch, time.time_ns() + repeat))
            elapsed = (time.perf_counter() - started) * 1000
            if response.status_code != 200:
                failures += 1
            samples.append(elapsed)
        row = stats(samples, batch)
        row["failure_rate"] = failures / len(samples)
        db.add(
            LatencyBenchmark(
                batch_size=batch,
                concurrency=1,
                cold=False,
                stage="full_http",
                n=row["n"],
                mean_ms=row["mean_ms"],
                median_ms=row["median_ms"],
                p95_ms=row["p95_ms"],
                p99_ms=row["p99_ms"],
                max_ms=row["max_ms"],
                tps=row["tps"],
                failure_rate=row["failure_rate"],
                hardware=hardware,
                config={"note": "Warm HTTP score-batch through the running API. Source is api, so high scores can enter the queue. These rows start at pool index 120 to avoid the leading fraud block.", "target_p95_ms": 50},
            )
        )
        summary.append({"batch": batch, **row, "p95_vs_50": "inside" if row["p95_ms"] <= 50 else "outside"})

    def one_batch():
        with httpx.Client(base_url=base, timeout=30) as local:
            response = local.post("/api/v1/transactions/score-batch", headers=headers, json=payload(10, time.time_ns()))
            response.raise_for_status()

    for workers in (4,):
        samples = []
        with ThreadPoolExecutor(max_workers=workers) as pool_exec:
            for _ in range(15):
                started = time.perf_counter()
                list(pool_exec.map(lambda _: one_batch(), range(workers)))
                samples.append((time.perf_counter() - started) * 1000)
        row = stats(samples, 10 * workers)
        db.add(
            LatencyBenchmark(
                batch_size=10,
                concurrency=workers,
                cold=False,
                stage="full_http_concurrent_wall",
                n=row["n"],
                mean_ms=row["mean_ms"],
                median_ms=row["median_ms"],
                p95_ms=row["p95_ms"],
                p99_ms=row["p99_ms"],
                max_ms=row["max_ms"],
                tps=row["tps"],
                failure_rate=0,
                hardware=hardware,
                config={"note": "Wall time for 4 concurrent HTTP batch-10 requests."},
            )
        )
        summary.append({"batch": 10, "concurrency": workers, **row})
    db.commit()
    db.close()
    print({"summary": summary})


if __name__ == "__main__":
    main()
