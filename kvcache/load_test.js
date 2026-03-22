import http from "k6/http";
import { check, sleep } from "k6";
import { randomString } from "https://jslib.k6.io/k6-utils/1.4.0/index.js";

export const options = {
  stages: [
    { duration: "10s", target: 20 },   // ramp up
    { duration: "30s", target: 50 },   // sustained load
    { duration: "10s", target: 0 },    // ramp down
  ],
  thresholds: {
    http_req_duration: ["p(95)<200"],  // 95% of requests under 200ms
  },
};

const BASE_URL = "http://localhost:8000";

export default function () {
  const key = `key-${randomString(8)}`;

  // PUT
  const putRes = http.put(
    `${BASE_URL}/keys/${key}`,
    JSON.stringify({ value: `value-${randomString(16)}`, ttl_seconds: 60 }),
    { headers: { "Content-Type": "application/json" } }
  );
  check(putRes, { "PUT 200": (r) => r.status === 200 });

  // GET - eventual consistent
  const getRes = http.get(`${BASE_URL}/keys/${key}?consistent=false`);
  check(getRes, { "GET 200": (r) => r.status === 200 });

  // GET - strong consistent
  const getConsistentRes = http.get(`${BASE_URL}/keys/${key}?consistent=true`);
  check(getConsistentRes, { "GET consistent 200": (r) => r.status === 200 });

  // Soft delete
  const delRes = http.del(`${BASE_URL}/keys/${key}?hard=false`);
  check(delRes, { "DELETE 200": (r) => r.status === 200 });

  // GET after delete - should 404
  const getDelRes = http.get(`${BASE_URL}/keys/${key}`);
  check(getDelRes, { "GET after delete 404": (r) => r.status === 404 });

  sleep(0.1);
}