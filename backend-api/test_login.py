import requests
API_KEY = 'AIzaSyBNYSutOF5N7-Zg3lKI6jjkbbYkT1EKg8o'
res = requests.post(
    f'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}',
    json={'email': 'doctor@ehrnexus.com', 'password': 'password123', 'returnSecureToken': True}
)
print('Doctor login:', res.json())
