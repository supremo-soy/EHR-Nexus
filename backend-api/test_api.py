import requests

headers = {
    'Authorization': 'Bearer test'
}

res = requests.get('http://localhost:5000/api/patients/', headers=headers)
print(res.text)
