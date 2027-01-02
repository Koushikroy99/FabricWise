"""Generate operator credentials locally. Redirect only into a protected location."""
import base64
import hashlib
import secrets
import sys

if __name__ == "__main__":
    if sys.argv[1:] == ["key"]:
        print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())
    elif sys.argv[1:] == ["user"]:
        token = secrets.token_urlsafe(32)
        print("Access token (deliver privately):", token)
        print("token_sha256 (configuration):", hashlib.sha256(token.encode()).hexdigest())
    else:
        raise SystemExit("Usage: python console/tools/team_credentials.py key|user")
