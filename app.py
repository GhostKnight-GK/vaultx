"""Run VaultX locally: python app.py"""

from waitress import serve

from app import create_app

if __name__ == "__main__":
    print("VaultX is running at http://127.0.0.1:5000  (Ctrl+C to stop)", flush=True)
    serve(create_app(), host="127.0.0.1", port=5000)
