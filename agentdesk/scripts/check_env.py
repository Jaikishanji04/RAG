"""check_env.py — Reports which env variables are present/missing/malformed.

Run: python scripts/check_env.py
Never prints actual secret values.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", override=False)

VARS: list[dict] = [
    # name, required, phase, validator_hint
    {"name": "HF_API_TOKEN",               "required": True,  "phase": 1, "hint": "starts with hf_"},
    {"name": "SUPABASE_URL",               "required": True,  "phase": 1, "hint": "starts with https://"},
    {"name": "SUPABASE_ANON_KEY",          "required": True,  "phase": 1, "hint": "starts with sb_publishable_"},
    {"name": "SUPABASE_SERVICE_ROLE_KEY",  "required": True,  "phase": 1, "hint": "starts with sb_secret_"},
    {"name": "SUPABASE_DB_URL",            "required": True,  "phase": 1, "hint": "starts with postgresql://"},
    {"name": "SUPABASE_BUCKET",            "required": True,  "phase": 1, "hint": "non-empty string"},
    {"name": "FERNET_KEY",                 "required": True,  "phase": 1, "hint": "44-char base64"},
    {"name": "APP_SECRET_KEY",             "required": True,  "phase": 1, "hint": "hex string len>=32"},
    {"name": "GOOGLE_OAUTH_CLIENT_ID",     "required": True,  "phase": 5, "hint": "ends with .apps.googleusercontent.com"},
    {"name": "GOOGLE_OAUTH_CLIENT_SECRET", "required": True,  "phase": 5, "hint": "starts with GOCSPX-"},
    {"name": "GOOGLE_REDIRECT_URI",        "required": False, "phase": 5, "hint": "http(s):// URL"},
    {"name": "AZURE_CLIENT_ID",            "required": False, "phase": 5, "hint": "UUID format"},
    {"name": "AZURE_CLIENT_SECRET",        "required": False, "phase": 5, "hint": "non-empty"},
    {"name": "FILESTORE_BACKEND",          "required": False, "phase": 1, "hint": "supabase or s3"},
    {"name": "DEMO_MODE",                  "required": False, "phase": 1, "hint": "true or false"},
    {"name": "SMTP_HOST",                  "required": False, "phase": 8, "hint": "hostname"},
]

VALIDATORS: dict[str, str] = {
    "HF_API_TOKEN": r"^hf_",
    "SUPABASE_URL": r"^https://",
    "SUPABASE_ANON_KEY": r"^sb_publishable_",
    "SUPABASE_SERVICE_ROLE_KEY": r"^sb_secret_",
    "SUPABASE_DB_URL": r"^postgresql://",
    "FERNET_KEY": r"^[A-Za-z0-9+/\-_]{43}=?$",
    "APP_SECRET_KEY": r"^[0-9a-f]{32,}$",
    "GOOGLE_OAUTH_CLIENT_ID": r"\.apps\.googleusercontent\.com$",
    "GOOGLE_OAUTH_CLIENT_SECRET": r"^GOCSPX-",
}

GREEN, RED, YELLOW, RESET = "\033[92m", "\033[91m", "\033[93m", "\033[0m"
OK = f"{GREEN}✓ OK{RESET}"
MISSING = f"{RED}✗ MISSING{RESET}"
MALFORMED = f"{YELLOW}⚠ MALFORMED{RESET}"
OPTIONAL_MISSING = f"{YELLOW}– not set (optional){RESET}"

errors = 0
print("\n=== AgentDesk Environment Check ===\n")
print(f"{'Variable':<35} {'Status':<20} {'Phase':<8} {'Hint'}")
print("-" * 85)

for v in VARS:
    name = v["name"]
    val = os.getenv(name, "")
    phase = f"P{v['phase']}"
    hint = v["hint"]
    if not val:
        status = MISSING if v["required"] else OPTIONAL_MISSING
        if v["required"]:
            errors += 1
    elif name in VALIDATORS and not re.search(VALIDATORS[name], val):
        status = MALFORMED
        errors += 1
    else:
        status = OK
    print(f"{name:<35} {status:<30} {phase:<8} {hint}")

print()
if errors:
    print(f"{RED}✗ {errors} issue(s) found. Fix them before running the app.{RESET}")
    sys.exit(1)
else:
    print(f"{GREEN}✓ All required variables are set. Ready to run!{RESET}")
