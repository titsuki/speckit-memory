"""Conservative, local filtering. No environment enumeration or remote calls."""

import getpass
import re
import socket
from pathlib import Path

REDACTED = "[REDACTED]"
OPAQUE_TOKEN = re.compile(
    r"(?<![\w])(?=[A-Za-z0-9_+/=-]{32,}(?![\w]))"
    r"(?=[A-Za-z0-9_+/=-]*[A-Za-z])(?=[A-Za-z0-9_+/=-]*\d)[A-Za-z0-9_+/=-]{32,}"
)


class Privacy:
    def __init__(self, literals=()):
        local = [str(Path.home()), getpass.getuser(), socket.gethostname()]
        self.literals = sorted(set(literals) | {v for v in local if len(v) >= 3}, key=len, reverse=True)
        self.patterns = [
            re.compile(r"-----BEGIN [^-\n]*PRIVATE KEY-----.*?-----END [^-\n]*PRIVATE KEY-----", re.S),
            re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{15,}|github_pat_[A-Za-z0-9_]{15,}|sk-[A-Za-z0-9_-]{12,}|AKIA[A-Z0-9]{16}|ASIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"),
            re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
            re.compile(r"(?im)\b(?:authorization|bearer)\s*[:= ]\s*[^\n]+"),
            re.compile(r'''(?im)(?:["']?\b[\w.-]*(?:api[_-]?key|secret|token|password|passwd|credential|account|user(?:[_-]?(?:id|name))?|email|host(?:name)?|endpoint|tenant|region|deployment|database_url|connection_string)[\w.-]*["']?\s*[:=]\s*)[^\n]+'''),
            re.compile(r"\bgit@[^\s:]+:[^\s]+"),
            re.compile(r"\b[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
            re.compile(r"(?i)\b(?:https?|ssh|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqps?)://[^\s<>\"'`]+"),
            re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?![\w.])"),
            re.compile(r"(?i)(?<![\w])(?:[0-9a-f]{0,4}:){2,}[0-9a-f:]{0,39}(?:%\w+)?"),
            re.compile(r"(?:/(?:home|Users|private|var|tmp|opt|srv|etc|mnt|Volumes)/[^\s\"'`<>]+|[A-Za-z]:\\[^\s\"'`<>]+)"),
            re.compile(r"\b[\w.-]+\.(?:internal|local|localhost|lan|corp)\b", re.I),
            re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|dev|app|cloud|jp|co\.jp)\b", re.I),
            re.compile(r"(?<![\w])(?:\+\d(?:[ -]?\d){7,14}|0\d{1,3}-\d{1,4}-\d{3,4}|0\d{9,10})(?!\d)"),
            re.compile(r"\b\d{12}\b"),  # cloud account IDs
        ]

    def _clean_known(self, value: str) -> str:
        for literal in self.literals:
            value = value.replace(literal, REDACTED)
        for pattern in self.patterns:
            value = pattern.sub(REDACTED, value)
        return value

    def clean(self, value: str) -> str:
        return OPAQUE_TOKEN.sub(REDACTED, self._clean_known(value))

    def safe_source_path(self, name: str) -> bool:
        if not name.startswith("specs/"):
            return self.safe(name)
        # Spec evidence is cited by ID only. Keep full-path checks for known
        # patterns and literals, but don't join directories into a base64 token.
        return self._clean_known(name) == name and not any(
            OPAQUE_TOKEN.search(part) for part in name.split("/")
        )

    def safe(self, value: str) -> bool:
        return self.clean(value) == value
