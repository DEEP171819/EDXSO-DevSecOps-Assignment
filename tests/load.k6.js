import http from 'k6/http';
import { check } from 'k6';
import { SharedArray } from 'k6/data';
const tokens = new SharedArray('tokens', () => JSON.parse(open('./tokens.local.json')));
export const options = { scenarios: { burst: { executor: 'per-vu-iterations', vus: 50, iterations: 1, maxDuration: '2m' } } };
export default function () {
  const response = http.post((__ENV.TEST_URL || 'http://127.0.0.1:8080') + '/api/generate',
    JSON.stringify({prompt:'synthetic catalog video'}), {headers: {
      Authorization: 'Bearer '+tokens[__VU-1], 'Content-Type':'application/json',
      'Idempotency-Key': 'k6-'+__VU+'-'+Date.now()
    }});
  check(response, {'accepted': r => r.status === 202});
}
