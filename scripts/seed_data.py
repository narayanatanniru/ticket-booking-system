"""
Seed script: creates a test user, an event, and 50 seats via the API.
Run after `docker-compose up -d`:
    python scripts/seed_data.py
"""
import httpx
import sys
import json

BASE = "http://localhost:8080"


def main():
    # 1. Register organiser
    print("Registering organiser...")
    resp = httpx.post(f"{BASE}/api/v1/auth/register", json={
        "email": "organiser@tbs-dev.com",
        "password": "password123",
        "full_name": "TBS Organiser",
    })
    if resp.status_code not in (201, 409):
        print(f"Register failed: {resp.text}")
        sys.exit(1)
    if resp.status_code == 409:
        # Already exists — login
        resp = httpx.post(f"{BASE}/api/v1/auth/login", json={
            "email": "organiser@tbs-dev.com",
            "password": "password123",
        })
    token = resp.json()["access_token"]
    user_id = resp.json()["user"]["user_id"]
    print(f"  Organiser user_id: {user_id}")

    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create event
    print("Creating event...")
    resp = httpx.post(f"{BASE}/api/v1/events", headers=headers, json={
        "name": "Arijit Singh Live — Hyderabad",
        "description": "An unforgettable evening with Arijit Singh",
        "venue": "HITEX Exhibition Centre",
        "city": "Hyderabad",
        "event_date": "2026-06-15T19:00:00+05:30",
    })
    if resp.status_code != 201:
        print(f"Create event failed: {resp.text}")
        sys.exit(1)
    event = resp.json()
    event_id = event["event_id"]
    print(f"  Event ID: {event_id}")

    # 3. Create seats
    print("Creating 50 seats...")
    seats = []
    for row in ["A", "B", "C", "D", "E"]:
        for num in range(1, 11):
            category = "VIP" if row in ("A",) else ("PREMIUM" if row in ("B", "C") else "STANDARD")
            price = 5000 if category == "VIP" else (3000 if category == "PREMIUM" else 1500)
            seats.append({
                "section": "MAIN",
                "row_label": row,
                "seat_number": num,
                "category": category,
                "price": price,
            })

    resp = httpx.post(f"{BASE}/api/v1/events/{event_id}/seats", headers=headers, json=seats)
    if resp.status_code != 201:
        print(f"Create seats failed: {resp.text}")
        sys.exit(1)
    created_seats = resp.json()
    print(f"  Created {len(created_seats)} seats")

    # 4. Register a regular user
    print("Registering test user...")
    resp = httpx.post(f"{BASE}/api/v1/auth/register", json={
        "email": "user@tbs-dev.com",
        "password": "password123",
        "full_name": "Test User",
        "phone": "+91 9999999999",
    })
    if resp.status_code not in (201, 409):
        print(f"User register failed: {resp.text}")
        sys.exit(1)
    if resp.status_code == 409:
        resp = httpx.post(f"{BASE}/api/v1/auth/login", json={
            "email": "user@tbs-dev.com",
            "password": "password123",
        })

    user_token = resp.json()["access_token"]
    test_user_id = resp.json()["user"]["user_id"]
    print(f"  User ID: {test_user_id}")

    # Output IDs for test script
    seed_output = {
        "event_id": event_id,
        "seat_ids": [s["seat_id"] for s in created_seats[:3]],
        "organiser_token": token,
        "user_token": user_token,
        "user_id": test_user_id,
    }

    with open("scripts/.seed_output.json", "w") as f:
        json.dump(seed_output, f, indent=2)

    print("\nSeed complete! IDs written to scripts/.seed_output.json")
    print(json.dumps(seed_output, indent=2))


if __name__ == "__main__":
    main()
