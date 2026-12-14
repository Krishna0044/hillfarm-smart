"""
HillFarm Smart — Backend API Test Suite
Tests core endpoints against a running FastAPI instance.

Usage:
    python test_api.py [base_url]
Default base_url: http://127.0.0.1:8000
"""

import sys
import json
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime

DEFAULT_BASE_URL = "http://127.0.0.1:8000"

def make_request(url: str, method: str = "GET", data: dict = None, timeout: float = 10.0):
    """Make HTTP request using standard library urllib for zero external dependency in tests."""
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status_code = response.getcode()
            response_body = response.read().decode("utf-8")
            try:
                json_data = json.loads(response_body)
            except Exception:
                json_data = response_body
            return {"status_code": status_code, "data": json_data, "error": None}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        try:
            err_json = json.loads(err_body)
        except Exception:
            err_json = err_body
        return {"status_code": e.code, "data": err_json, "error": str(e)}
    except Exception as e:
        return {"status_code": 0, "data": None, "error": str(e)}

def run_tests(base_url: str):
    print("=" * 60)
    print(f" HillFarm Smart API Test Suite")
    print(f" Target: {base_url}")
    print(f" Time:   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    tests = []

    # 1. Test /health
    print("\n[1/5] Testing GET /health ...")
    res = make_request(f"{base_url}/health", method="GET")
    if res["status_code"] == 200 and isinstance(res["data"], dict) and res["data"].get("status") == "healthy":
        print("  --> PASS: Health check status = healthy")
        tests.append(("GET /health", True, f"status: {res['data'].get('status')}"))
    else:
        print(f"  --> FAIL: Expected status 200 & status='healthy', got {res['status_code']} - {res['error'] or res['data']}")
        tests.append(("GET /health", False, res["error"] or str(res["data"])))

    # 2. Test /api/farms
    print("\n[2/5] Testing GET /api/farms ...")
    res = make_request(f"{base_url}/api/farms", method="GET")
    if res["status_code"] == 200 and isinstance(res["data"], dict) and "farms" in res["data"]:
        farms_count = len(res["data"]["farms"])
        print(f"  --> PASS: Farms endpoint returned {farms_count} farm(s)")
        tests.append(("GET /api/farms", True, f"{farms_count} farms"))
    else:
        print(f"  --> FAIL: Failed to retrieve farms: {res['status_code']} - {res['error'] or res['data']}")
        tests.append(("GET /api/farms", False, res["error"] or str(res["data"])))

    # 3. Test /api/predict
    print("\n[3/5] Testing POST /api/predict ...")
    predict_payload = {
        "N": 60.0,
        "P": 45.0,
        "K": 50.0,
        "temperature": 22.5,
        "humidity": 80.0,
        "ph": 5.8,
        "rainfall": 1800.0,
        "slope_angle": 12.0,
        "soil_type": "Sandy Loam",
        "farm_id": "default"
    }
    res = make_request(f"{base_url}/api/predict", method="POST", data=predict_payload)
    if res["status_code"] == 200 and isinstance(res["data"], dict) and res["data"].get("success") is True:
        top_crop = res["data"].get("top_crop", "N/A")
        source = res["data"].get("source", "N/A")
        print(f"  --> PASS: Prediction successful! Top crop: {top_crop} (Source: {source})")
        tests.append(("POST /api/predict", True, f"top_crop: {top_crop}, source: {source}"))
    else:
        print(f"  --> FAIL: Prediction failed: {res['status_code']} - {res['error'] or res['data']}")
        tests.append(("POST /api/predict", False, res["error"] or str(res["data"])))

    # 4. Test /api/assistant/chat
    print("\n[4/5] Testing POST /api/assistant/chat ...")
    assistant_payload = {
        "question": "What crops grow best on a 15-degree slope?",
        "context": {"moisture": 32, "temperature": 26},
        "farm_id": "default",
        "language": "en"
    }
    res = make_request(f"{base_url}/api/assistant/chat", method="POST", data=assistant_payload)
    if res["status_code"] == 200 and isinstance(res["data"], dict) and res["data"].get("success") is True:
        source = res["data"].get("source", "N/A")
        answer_snip = (res["data"].get("answer", "")[:60] + "...") if len(res["data"].get("answer", "")) > 60 else res["data"].get("answer", "")
        print(f"  --> PASS: Assistant replied (Source: {source}): \"{answer_snip}\"")
        tests.append(("POST /api/assistant/chat", True, f"source: {source}"))
    else:
        print(f"  --> FAIL: Assistant chat failed: {res['status_code']} - {res['error'] or res['data']}")
        tests.append(("POST /api/assistant/chat", False, res["error"] or str(res["data"])))

    # 5. Test /api/irrigation/decision
    print("\n[5/5] Testing POST /api/irrigation/decision ...")
    irrigation_payload = {
        "moisture": 35.0,
        "rainfall_forecast": 0.0,
        "rain_detected": False,
        "crop": "tea",
        "source": "SIMULATED",
        "farm_id": "default",
        "temperature": 24.0
    }
    res = make_request(f"{base_url}/api/irrigation/decision", method="POST", data=irrigation_payload)
    if res["status_code"] == 200 and isinstance(res["data"], dict) and res["data"].get("success") is True:
        decision = res["data"].get("decision")
        action = res["data"].get("action")
        print(f"  --> PASS: Irrigation decision: {decision} (action: {action})")
        tests.append(("POST /api/irrigation/decision", True, f"decision: {decision}, action: {action}"))
    else:
        print(f"  --> FAIL: Irrigation decision failed: {res['status_code']} - {res['error'] or res['data']}")
        tests.append(("POST /api/irrigation/decision", False, res["error"] or str(res["data"])))

    # Summary
    print("\n" + "=" * 60)
    print(" TEST RESULTS SUMMARY")
    print("=" * 60)
    passed_count = sum(1 for _, ok, _ in tests if ok)
    total_count = len(tests)

    for name, ok, details in tests:
        status_str = "PASS" if ok else "FAIL"
        print(f"  [{status_str}] {name:30} ({details})")

    print("-" * 60)
    print(f"  Total: {total_count} | Passed: {passed_count} | Failed: {total_count - passed_count}")
    print("=" * 60)

    return passed_count == total_count

if __name__ == "__main__":
    target_url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE_URL
    success = run_tests(target_url)
    sys.exit(0 if success else 1)
