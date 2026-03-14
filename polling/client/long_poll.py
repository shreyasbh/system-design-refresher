"""
Long Polling Client

Calls /score/long with its current known version.
Server holds the connection open until score changes or timeout.
Client reconnects immediately after each response.

Key difference from short poll:
- Every response carries NEW data (or a timeout)
- Far fewer requests for the same number of score updates
- Connection is held open — server does the waiting, not the client
"""

import time
import httpx

BASE_URL = "http://localhost:8000"
LONG_POLL_TIMEOUT = 30  # seconds server holds connection open
RUN_DURATION = 60       # total run time

def run():
    print(f"[long-poll] Starting. Server timeout={LONG_POLL_TIMEOUT}s, running for {RUN_DURATION}s\n")

    current_version = 0
    total_requests = 0
    new_data_count = 0
    timeout_count = 0
    start = time.time()

    while time.time() - start < RUN_DURATION:
        try:
            req_start = time.time()

            # Pass current known version — server will wait until this changes
            resp = httpx.get(
                f"{BASE_URL}/score/long",
                params={"client_version": current_version, "timeout": LONG_POLL_TIMEOUT},
                timeout=LONG_POLL_TIMEOUT + 5  # httpx timeout slightly longer than server timeout
            )
            req_duration = time.time() - req_start
            data = resp.json()
            total_requests += 1

            if data["changed"]:
                new_data_count += 1
                current_version = data["version"]
                print(f"[long-poll] ✓ NEW data  | version={data['version']} team_a={data['team_a']} | held={req_duration:.1f}s | req #{total_requests}")
            else:
                # Timeout — server waited but no change. Reconnect immediately.
                timeout_count += 1
                print(f"[long-poll] ⟳ TIMEOUT   | version={data['version']} team_a={data['team_a']} | held={req_duration:.1f}s | req #{total_requests}")

        except Exception as e:
            print(f"[long-poll] ERROR: {e}")
            time.sleep(1)  # brief pause before retry on error

    print(f"\n[long-poll] SUMMARY")
    print(f"  Total requests : {total_requests}")
    print(f"  New data       : {new_data_count}")
    print(f"  Timeouts       : {timeout_count}")
    print(f"  Efficiency     : {100 * new_data_count // max(total_requests, 1)}% of requests carried new data")

if __name__ == "__main__":
    run()