import requests

try:
    response = requests.post(
        "http://localhost:5000/api/patients/",
        json={"name": "Test Patient", "age": 30}
    )
    print(f"Status Code: {response.status_code}")
    print(f"Response Body: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")
