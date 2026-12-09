"""Load API keys from a .env file (project root or api/.env) into the environment, without extra packages.
Lines look like  KEY=value  or  KEY = "value". Real environment variables win over the file. Never commit .env."""
import os
from pathlib import Path

for _env in (Path(__file__).resolve().parent.parent / ".env", Path(__file__).resolve().parent / ".env"):
    if _env.is_file():
        for _line in _env.read_text(encoding="utf-8").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _v = _line.split("=", 1)
            _k, _v = _k.strip().removeprefix("export ").strip(), _v.strip().strip('"').strip("'")
            if _k and _v and not os.environ.get(_k):
                os.environ[_k] = _v
