"""Settings shared by the server: loads .env and provides the token signing key."""
import os
import secrets
from pathlib import Path

from dotenv import dotenv_values, load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
MIN_SECRET_LENGTH = 32

# Example values that have appeared in this project's code and documentation.
# Anyone can read them, so they must never sign a login token.
KNOWN_EXAMPLE_KEYS = {
    "your-secret-key-change-in-production",
    "your-super-secret-jwt-key-minimum-32-characters",
    "change-this-to-a-secure-random-key",
    "generate-a-strong-random-key-here",
}


def is_safe_secret(value) -> bool:
    return bool(value) and len(value) >= MIN_SECRET_LENGTH and value not in KNOWN_EXAMPLE_KEYS


def resolve_secret_key(env_file: Path = ENV_FILE) -> str:
    """Return a private signing key, creating and saving one if none is set.

    The environment wins, then .env. A missing, short or example key is
    replaced by a random one saved to .env, so logins survive a restart.
    """
    saved = dotenv_values(env_file).get("SECRET_KEY") if env_file.exists() else None
    for candidate in (os.environ.get("SECRET_KEY"), saved):
        if is_safe_secret(candidate):
            return candidate

    new_key = secrets.token_hex(32)
    try:
        save_setting("SECRET_KEY", new_key, env_file)
        print("SECRET_KEY was missing or not safe. A new random key was saved to .env.")
    except OSError:
        print("SECRET_KEY was missing or not safe, and .env can't be written. "
              "Using a temporary key: everyone is signed out when the server restarts.")
    return new_key


def save_setting(name: str, value: str, env_file: Path = ENV_FILE) -> None:
    """Change one setting in .env and keep the others."""
    env_file.touch(mode=0o600, exist_ok=True)
    set_key(str(env_file), name, value, quote_mode="never")


# Real environment variables take priority over .env.
load_dotenv(ENV_FILE)
