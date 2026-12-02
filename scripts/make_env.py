"""Create .env from .env.example with a freshly generated JWT_SECRET.

Run from the repository root: python3 scripts/make_env.py
"""

import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"

if target.exists():
    sys.exit(".env already exists, leaving it alone")

lines = (root / ".env.example").read_text().splitlines()
secret = secrets.token_urlsafe(48)
lines = [f"JWT_SECRET={secret}" if line.startswith("JWT_SECRET=") else line for line in lines]
target.write_text("\n".join(lines) + "\n")
print("Created .env with a new JWT_SECRET")
