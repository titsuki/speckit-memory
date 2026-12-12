"""Subprocess JSON protocol for trusted, plugin-owned document generators."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .core import LIMIT, MemoryError, encoded

TIMEOUT = 60
# A JSON string may escape every UTF-8 byte as six ASCII characters.
OUTPUT_LIMIT = LIMIT * 6 + 1024


def invoke(script: Path, payload) -> str:
    # Neither project paths nor ambient credentials are passed as inputs. This is
    # process separation, not a sandbox: installed generator code must be trusted.
    with tempfile.TemporaryDirectory(prefix="memory-generator-") as work, tempfile.TemporaryFile() as output:
        try:
            result = subprocess.run(
                [sys.executable, "-B", "-E", "-s", "-X", "utf8", str(script.resolve())],
                input=encoded(payload), stdout=output, stderr=subprocess.DEVNULL,
                cwd=work, env={"PATH": os.defpath}, timeout=TIMEOUT, check=False,
            )
        except subprocess.TimeoutExpired:
            raise MemoryError("Plugin generator timed out; no drafts were saved") from None
        except OSError:
            raise MemoryError("Unable to start plugin generator; no drafts were saved") from None
        if result.returncode:
            raise MemoryError("Plugin generator failed; no drafts were saved")
        if output.seek(0, os.SEEK_END) > OUTPUT_LIMIT:
            raise MemoryError("Plugin generator output exceeds its size limit")
        output.seek(0)
        try:
            response = json.loads(output.read(OUTPUT_LIMIT + 1).decode("utf-8"))
        except (UnicodeError, ValueError, RecursionError):
            raise MemoryError("Plugin generator returned invalid UTF-8 JSON") from None
    if (not isinstance(response, dict) or set(response) != {"schema_version", "target", "content"}
            or response["schema_version"] != "2.0" or response["target"] != payload["document"]["target"]
            or not isinstance(response["content"], str)):
        raise MemoryError("Plugin generator returned an invalid document response")
    if "\x00" in response["content"]:
        raise MemoryError("Plugin generator returned non-text content")
    try:
        response["content"].encode("utf-8")
    except UnicodeError:
        raise MemoryError("Plugin generator returned invalid UTF-8 content") from None
    return response["content"]
