"""
SSE Client

Connects once to /score/stream and receives all score updates over that single connection.
Tracks how many events received and total connection count (should be 1).

Install: pip install httpx
"""

import httpx
import json
import time

BASE_URL = "http://localhost:8000"
RUN_DURATION = 60


def run():
    print(f"[sse-client] Connecting to {BASE_URL}/score/stream\n")

    total_connections = 0
    events_received = 0
    start = time.time()

    # httpx streaming context — keeps connection open, reads chunks as they arrive
    with httpx.stream("GET", f"{BASE_URL}/score/stream", timeout=RUN_DURATION + 5) as response:
        total_connections += 1
        print(f"[sse-client] Connected (connection #{total_connections})")

        for line in response.iter_lines():
            if time.time() - start > RUN_DURATION:
                break

            # SSE lines start with "data: "
            if line.startswith("data:"):
                raw = line[len("data:"):].strip()
                try:
                    data = json.loads(raw)
                    events_received += 1
                    print(
                        f"[sse-client] Event #{events_received} | "
                        f"event={data.get('event')} | "
                        f"version={data.get('version')} | "
                        f"team_a={data.get('team_a')}"
                    )
                except json.JSONDecodeError:
                    pass

    print(f"\n[sse-client] SUMMARY")
    print(f"  Total connections : {total_connections}  ← key metric, should be 1")
    print(f"  Events received   : {events_received}")
    print(f"  Duration          : {int(time.time() - start)}s")


if __name__ == "__main__":
    run()