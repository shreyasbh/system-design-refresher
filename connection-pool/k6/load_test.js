import http from "k6/http";
import { check, sleep } from "k6";
import { Trend, Rate } from "k6/metrics";

// Custom metrics
const noPoolLatency = new Trend("no_pool_latency", true);
const withPoolLatency = new Trend("with_pool_latency", true);
const noPoolErrors = new Rate("no_pool_errors");
const withPoolErrors = new Rate("with_pool_errors");

export const options = {
  scenarios: {
    // Ramp up to 100 concurrent users over 30s, hold for 60s
    no_pool_test: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: "15s", target: 200 },
        { duration: "30s", target: 200 },
        { duration: "15s", target: 0 },
      ],
      exec: "testNoPool",
    },
    with_pool_test: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: "15s", target: 200 },
        { duration: "30s", target: 200 },
        { duration: "15s", target: 0 },
      ],
      exec: "testWithPool",
      startTime: "65s", // Run after no-pool test completes
    },
  },
  thresholds: {
    // With pool should be significantly faster
    with_pool_latency: ["p(95)<200"],   // 95th percentile under 200ms
    with_pool_errors: ["rate<0.01"],    // Less than 1% errors
  },
};

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";

export function testNoPool() {
  const res = http.get(`${BASE_URL}/no-pool`);
  
  noPoolLatency.add(res.timings.duration);
  noPoolErrors.add(res.status !== 200);
  
  check(res, {
    "no-pool status 200": (r) => r.status === 200,
  });
  
  sleep(0.1);
}

export function testWithPool() {
  const res = http.get(`${BASE_URL}/with-pool`);
  
  withPoolLatency.add(res.timings.duration);
  withPoolErrors.add(res.status !== 200);
  
  check(res, {
    "with-pool status 200": (r) => r.status === 200,
  });
  
  sleep(0.1);
}