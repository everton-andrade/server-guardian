// Optional k6 OSS read-only baseline. Inject token through the environment.
import http from 'k6/http';
import {check} from 'k6';
export const options = {vus: 5, duration: '30s', thresholds: {http_req_failed: ['rate<0.01']}};
export default function () {
  const response = http.get(`${__ENV.SG_API_URL || 'http://127.0.0.1:18765'}/v1/orders/${__ENV.SG_ORDER_ID}`, {
    headers: {Authorization: `Bearer ${__ENV.SG_API_TOKEN}`},
  });
  check(response, {'order readable': (r) => r.status === 200});
}
