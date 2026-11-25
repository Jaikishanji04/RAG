"""generate_keys.py — Prints a fresh Fernet key and app secret.

Run: python scripts/generate_keys.py
Copy the output into your .env file.
"""
import secrets

from cryptography.fernet import Fernet

fernet_key = Fernet.generate_key().decode()
app_secret = secrets.token_hex(32)

print("\n=== Generated Keys (copy these into your .env) ===\n")
print(f"FERNET_KEY={fernet_key}")
print(f"APP_SECRET_KEY={app_secret}")
print("\n⚠️  Store these securely. Never commit them to git.\n")
