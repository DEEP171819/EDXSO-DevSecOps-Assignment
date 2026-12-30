import hashlib
import hmac
import os
import re
import sys

def secret():
    value = os.getenv("TOKEN_SECRET", "")
    if len(value) < 32 or value == "replace_with_random_value_at_least_32_chars":
        raise RuntimeError("Set TOKEN_SECRET to a random value of at least 32 characters")
    return value.encode()

def token_for(user):
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", user):
        raise ValueError("Invalid synthetic user name")
    signature = hmac.new(secret(), user.encode(), hashlib.sha256).hexdigest()
    return f"{user}.{signature}"

def identify(header):
    if not header.startswith("Bearer "):
        return None
    value = header[7:]
    try:
        user, _ = value.split(".", 1)
        return user if hmac.compare_digest(token_for(user), value) else None
    except ValueError:
        return None

if __name__ == "__main__":
    print(token_for(sys.argv[1]))
