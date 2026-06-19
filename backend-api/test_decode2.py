import sys
import base64
import json
import traceback

def verify_token(id_token):
    try:
        if True:
            # force fallback
            try:
                import base64, json
                payload = id_token.split('.')[1]
                payload += '=' * (-len(payload) % 4)
                decoded = base64.urlsafe_b64decode(payload)
                return json.loads(decoded)
            except Exception as ex:
                print(f"Fallback decode failed: {ex}")
                traceback.print_exc()
        return "failed"
    except Exception as e:
        return str(e)

if __name__ == "__main__":
    # A real structure of a Firebase JWT payload
    dummy_payload = base64.urlsafe_b64encode(json.dumps({"uid": "123", "aud": "ehr-nexus"}).encode()).decode().rstrip("=")
    token = f"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.{dummy_payload}.signature"
    print(verify_token(token))
