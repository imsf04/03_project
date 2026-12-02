"""Check the course skeleton outside its three marked editing regions."""

import re
from hashlib import sha256
from pathlib import Path

SUBMISSION = Path(__file__).resolve().parents[1] / "gomoku.py"

# Digest of the protected bytes in 2f3c24d:project_skeleton.py, including markers.
PROTECTED_SHA256 = "49ac6587bbd76aee8a5366c7640688bb00f6d1d6042e850898266b5f475f0fd5"
MARKER = rb"^    #{75} *\r\n"
REGION = re.compile(
    rb"(" + MARKER + rb").*?(" + MARKER + rb")", re.MULTILINE | re.DOTALL
)


def check_skeleton(source: bytes) -> None:
    if re.search(rb"(?<!\r)\n|\r(?!\n)", source):
        raise SystemExit(f"{SUBMISSION.name} must retain its CRLF line endings")

    protected = REGION.sub(rb"\1\2", source)
    if sha256(protected).hexdigest() != PROTECTED_SHA256:
        raise SystemExit("Course skeleton changed outside its three marked regions")


if __name__ == "__main__":
    check_skeleton(SUBMISSION.read_bytes())
    print(SUBMISSION.name)
