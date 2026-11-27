import os
import sys
import time

import httpx

BASE_URL = os.getenv("ORCHESTRATOR_BASE_URL", "http://localhost:8000")


def wait_for_health(client: httpx.Client, timeout_seconds: int = 45) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            resp = client.get(f"{BASE_URL}/health")
            if resp.status_code == 200 and resp.json().get("rabbitmq") == "connected":
                print("Health check passed:", resp.json())
                return
        except httpx.HTTPError:
            pass
        time.sleep(2)
    raise RuntimeError("Orchestrator did not become healthy within timeout.")


def main() -> int:
    with httpx.Client(timeout=15.0) as client:
        wait_for_health(client)

        order_payload = {
            "customer_id": "CUST-E2E-001",
            "customer_email": "e2e@enterprise.com",
            "currency": "USD",
            "total_amount": 350.0,
            "items": [
                {
                    "item_id": "SKU-E2E-1",
                    "name": "Enterprise Gateway Module",
                    "quantity": 1,
                    "unit_price": 350.0,
                }
            ],
        }
        order_res = client.post(f"{BASE_URL}/api/v1/webhooks/order", json=order_payload)
        order_res.raise_for_status()
        saga_id = order_res.json()["saga_id"]
        print("Order webhook accepted. Saga ID:", saga_id)

        legacy_payload = {
            "account_number": "LEGACY-E2E-99",
            "contact_email": "legacy@enterprise.com",
            "curr": "USD",
            "order_total": 120.0,
            "line_items": [{"sku": "VALVE-1", "description": "Control Valve", "qty": 2, "cost": 60.0}],
        }
        legacy_res = client.post(f"{BASE_URL}/api/v1/webhooks/legacy-order", json=legacy_payload)
        legacy_res.raise_for_status()
        legacy_saga_id = legacy_res.json()["saga_id"]
        print("Legacy webhook accepted. Saga ID:", legacy_saga_id)

        time.sleep(3)

        for sid in (saga_id, legacy_saga_id):
            status_res = client.get(f"{BASE_URL}/api/v1/sagas/{sid}")
            status_res.raise_for_status()
            data = status_res.json()
            print(f"Saga {sid} status: {data['status']} (step={data['current_step']})")
            if data["status"] not in ("COMPLETED", "COMPENSATED"):
                raise RuntimeError(f"Unexpected terminal status for {sid}: {data['status']}")

            timeline_res = client.get(f"{BASE_URL}/api/v1/sagas/{sid}/timeline")
            timeline_res.raise_for_status()
            print(f"Saga {sid} timeline events: {len(timeline_res.json()['events'])}")

        stats_res = client.get(f"{BASE_URL}/api/v1/sagas/stats")
        stats_res.raise_for_status()
        print("Saga aggregate stats:", stats_res.json())

        dlq_res = client.get(f"{BASE_URL}/api/v1/admin/dlq?limit=10")
        dlq_res.raise_for_status()
        print("DLQ inspect response:", dlq_res.json())

        metrics_res = client.get(f"{BASE_URL}/metrics")
        metrics_res.raise_for_status()
        if "saga_executions_total" not in metrics_res.text:
            raise RuntimeError("Expected saga_executions_total in /metrics output")
        print("Prometheus /metrics verified successfully.")

        ready_res = client.get(f"{BASE_URL}/health/ready")
        ready_res.raise_for_status()
        print("Readiness probe verified:", ready_res.json())

    print("Live End-to-End verification completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

