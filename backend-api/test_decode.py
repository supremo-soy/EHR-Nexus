import sys
import base64
import json

def test_decode(id_token):
    try:
        payload = id_token.split('.')[1]
        payload += '=' * (-len(payload) % 4)
        decoded = base64.urlsafe_b64decode(payload)
        return json.loads(decoded)
    except Exception as ex:
        return f"Fallback decode failed: {ex}"

if __name__ == "__main__":
    # dummy jwt for testing (header.payload.signature)
    dummy_payload = base64.urlsafe_b64encode(json.dumps({"uid": "123", "aud": "ehr-nexus"}).encode()).decode().rstrip("=")
    token = f"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.{dummy_payload}.signature"
    print(test_decode(token))
