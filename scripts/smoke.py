"""Exercise the running local demo over real HTTP. Run with the project venv Python."""
import json
from pathlib import Path
import sys
import time
import uuid

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.config import Settings  # noqa: E402


def main():
    settings = Settings.from_env()
    with httpx.Client(base_url="http://127.0.0.1:8000/api", trust_env=False, timeout=10) as client:
        login = client.post("/auth/login", json={
            "email": "admin@relay.example", "password": "DemoAdmin123!",
        })
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        products = client.get("/products").json()
        customers = client.get("/customers").json()
        product = next(p for p in products if p["available"] > 0)
        control = client.put("/demo/billing", json={"mode": "lose_response_next"})
        control.raise_for_status()
        key = str(uuid.uuid4())
        body = {"customer_id": customers[0]["id"], "items": [{
            "product_id": product["id"], "quantity": 1,
        }], "notes": "HTTP smoke test: lost acknowledgement and safe retry."}
        first = client.post("/orders", json=body, headers={"Idempotency-Key": key})
        replay = client.post("/orders", json=body, headers={"Idempotency-Key": key})
        assert first.status_code == 201 and replay.status_code == 200
        order_id = first.json()["id"]
        assert replay.json()["id"] == order_id
        order = None
        for _ in range(80):
            order = next(o for o in client.get("/orders").json() if o["id"] == order_id)
            if order["status"] == "invoiced":
                break
            time.sleep(0.25)
        assert order["status"] == "invoiced", "Worker did not finish within 20 seconds"
        job = next(j for j in client.get("/integrations").json() if j["order_id"] == order_id)
        assert job["status"] == "succeeded" and job["total_attempts"] == 2
        with httpx.Client(trust_env=False, timeout=10) as billing:
            invoices = billing.get(settings.billing_url + "/api/invoices", headers={
                "X-Service-Key": settings.billing_service_key,
            })
            invoices.raise_for_status()
            matching = [x for x in invoices.json() if x["order_id"] == order_id]
            assert len(matching) == 1 and matching[0]["id"] == order["invoice_id"]
        fulfil = client.post("/orders/" + order_id + "/fulfil")
        assert fulfil.status_code == 200 and fulfil.json()["status"] == "fulfilled"
        # Repeating fulfilment must not dispatch stock a second time.
        assert client.post("/orders/" + order_id + "/fulfil").status_code == 200
        print(json.dumps({
            "result": "passed", "order": order["number"],
            "invoice_count_for_order": len(matching), "billing_attempts": job["total_attempts"],
            "order_request_replay": "same persisted order", "final_status": "fulfilled",
        }, indent=2))


if __name__ == "__main__":
    main()
