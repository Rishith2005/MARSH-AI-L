import json
import sys
import urllib.error
import urllib.request


def post(url, message):
    payload = json.dumps({"message": message}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.getcode(), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"raw": body}
        return e.code, parsed


def main():
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"
    url = f"{base_url.rstrip('/')}/chat"
    blocked4 = 0
    for i in range(120):
        code, resp = post(url, f"Safe burst message {i}")
        if resp.get("blocked") and resp.get("layer") == 4:
            blocked4 += 1
    print({"layer4_blocks": blocked4})


if __name__ == "__main__":
    main()

