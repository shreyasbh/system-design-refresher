"""
Short Polling Client

Calls /score/short every 2 seconds regardless of whether score changed.
Tracks how many requests returned NEW data vs SAME data.

This is the waste you're trying to measure:
- Total requests made
- Requests with actual new data
- Wasted requests (same data as last time)
"""

import time
import httpx

BASE_URL = "http://localhost:8000"
POLL_INTERVAL = 2  # seconds between each request
RUN_DURATION = 60  # run for 60 seconds

def run():
    print(f"[short-poll] Starting. Polling every {POLL_INTERVAL}s for {RUN_DURATION}s\n")

    last_version = -1
    total_requests = 0
    new_data_count = 0
    wasted_count = 0
    start = time.time()

    while time.time() - start < RUN_DURATION:
        try:
            resp = httpx.get(f"{BASE_URL}/score/short", timeout=5)
            data = resp.json()
            total_requests += 1

            if data["version"] != last_version:
                # Score actually changed
                new_data_count += 1
                last_version = data["version"]
                print(f"[short-poll] ✓ NEW data  | version={data['version']} team_a={data['team_a']} | req #{total_requests}")
            else:
                # Same score as before — wasted request
                wasted_count += 1
                print(f"[short-poll] ✗ NO change | version={data['version']} team_a={data['team_a']} | req #{total_requests}")

        except Exception as e:
            print(f"[short-poll] ERROR: {e}")

        time.sleep(POLL_INTERVAL)

    print(f"\n[short-poll] SUMMARY")
    print(f"  Total requests : {total_requests}")
    print(f"  New data       : {new_data_count}")
    print(f"  Wasted         : {wasted_count} ({100 * wasted_count // total_requests}% waste)")

if __name__ == "__main__":
    run()