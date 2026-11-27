import asyncio
import os
import sys
import time
from uuid import uuid4

import httpx

BASE_URL = os.getenv("ORCHESTRATOR_BASE_URL", "http://localhost:8000")
TOTAL_REQUESTS = int(os.getenv("SMOKE_TOTAL_REQUESTS", "10"))


async def send_order(client: httpx.AsyncClient, index: int) -> str:
    payload = {
        "order_id": f"ORD-SMOKE-{index}-{uuid4().hex[:6].upper()}",
        "customer_id": f"CUST-SMOKE-{index}",
        "customer_email": f"smoke{index}@enterprise.com",
        "currency": "USD",
        "total_amount": 100.0 + index,
        "items": [
            {"item_id": f"SKU-{index}", "name": "Smoke Test Item", "quantity": 1, "unit_price": 100.0 + index}
        ],
    }
    resp = await client.post(f"{BASE_URL}/api/v1/webhooks/order", json=payload)
    resp.raise_for_status()
    return resp.json()["saga_id"]


async def run_smoke_load() -> int:
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=15.0) as client:
        saga_ids = await asyncio.gather(*(send_order(client, i) for i in range(TOTAL_REQUESTS)))
        await asyncio.sleep(3)
        stats_resp = await client.get(f"{BASE_URL}/api/v1/sagas/stats")
        stats_resp.raise_for_status()
        elapsed = time.perf_counter() - start
        print(f"Dispatched {len(saga_ids)} concurrent sagas in {elapsed:.2f}s.")
        print("Current saga stats:", stats_resp.json())
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run_smoke_load()))
