"""Create local secrets once. Do not commit the resulting .env."""

import os
import secrets
from pathlib import Path

path = Path(".env")
if path.exists():
    raise SystemExit(".env already exists. Keeping your existing keys.")
with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
    for name in ("POSTGRES_PASSWORD", "RUNTIME_PASSWORD", "READER_KEY", "WRITER_KEY"):
        print(f"{name}={secrets.token_hex(32)}", file=out)
print("Local .env created. Only the reader key may be shared.")
