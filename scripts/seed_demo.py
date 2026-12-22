"""Create a local demo account for trying VaultX. Do not run this on a real deployment.

    python scripts/seed_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.database import users  # noqa: E402
from app.services.authentication import hash_password  # noqa: E402

DEMO = {"full_name": "Demo User", "email": "demo@vaultx.test", "username": "demo"}
DEMO_PASSWORD = "demo"  # local demo only

app = create_app()
with app.app_context():
    if users.find_by_identifier(DEMO["username"]):
        print("Demo account already exists.")
    else:
        users.create(**DEMO, password_hash=hash_password(DEMO_PASSWORD))
        print("Demo account created. The sign-in details are in scripts/seed_demo.py.")
