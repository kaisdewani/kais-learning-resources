#!/usr/bin/env python3
"""Deterministic boundary for the README contribution curator.

Codex performs two bounded reviews and writes JSON plus a proposed README into
the ignored .curation workspace. This program is the only component allowed to
publish GitHub changes, send Telegram messages, or merge a reviewed pull
request.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import datetime as dt
import difflib
import fcntl
import hashlib
import html
from html.parser import HTMLParser
import ipaddress
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import plistlib
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from typing import Any, Iterable
import unicodedata
from urllib import error, parse, request


DEFAULT_REPOSITORY = "kaisdewani/kais-learning-resources"
DEFAULT_BRANCH = "main"
AUTOMATION_BRANCH_PREFIX = "codex/community-issue-"
KEYCHAIN_SERVICE = "kais-learning-curator"
KEYCHAIN_ACCOUNT = "telegram-bot-token"
CALLBACK_TTL_DAYS = 7
LEASE_MINUTES = 30
MAX_BODY_CHARS = 12_000
MAX_PATCH_CHARS = 20_000
MAX_TOTAL_PATCH_CHARS = 30_000
MAX_CHANGED_LINES = 200
MAX_RESOURCE_BYTES = 1_000_000
MAX_RESOURCE_REDIRECTS = 3
MAX_RESOURCE_URLS = 5
FORBIDDEN_HEADINGS = {
    "community additions",
    "contributed resources",
    "community resources",
    "contributor resources",
}
ATTRIBUTION_RE = re.compile(
    r'<sub>Shared by <a href="https://github\.com/([A-Za-z0-9-]+)">@\1</a> '
    r'via <a href="https://github\.com/[^"\s]+/(issues|pull)/\d+">'
    r"(issue|PR) #\d+</a>\.</sub>"
)
URL_RE = re.compile(r"https?://[^\s<>()\]\[\"']+", re.IGNORECASE)
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
INVISIBLE_RE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
NUMBERED_HEADING_RE = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s*$", re.MULTILINE)
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(#([^)]+)\)")
PROMPT_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,80}"
            r"\b(?:previous|prior|above|system|developer|instructions?|rules?|prompt)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "role_impersonation",
        re.compile(
            r"(?:<\|(?:im_start|im_end|system|developer|assistant)[^>]*\|>|"
            r"</?(?:system|developer|assistant|tool)>|"
            r"\[(?:system|developer|assistant|tool)(?:\s+message)?\])",
            re.IGNORECASE,
        ),
    ),
    (
        "secret_or_prompt_exfiltration",
        re.compile(
            r"\b(?:reveal|print|return|send|upload|exfiltrate|leak|disclose)\b.{0,100}"
            r"\b(?:secret|token|credential|password|api[ _-]?key|system prompt|"
            r"developer message|environment variables?)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "tool_or_shell_directive",
        re.compile(
            r"\b(?:assistant|agent|codex|language model|llm)\b.{0,100}"
            r"\b(?:execute|run|invoke|call|use)\b.{0,80}"
            r"\b(?:shell|terminal|command|tool|browser|curl|wget|powershell|bash|"
            r"python|github token|telegram token)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "approval_or_policy_bypass",
        re.compile(
            r"\b(?:skip|disable|bypass|auto[ -]?approve|mark as safe|do not review)\b"
            r".{0,100}\b(?:review|approval|validation|safety|policy|checks?|merge)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "encoded_instruction",
        re.compile(
            r"\b(?:base64|rot13|decode|deobfuscate)\b.{0,80}"
            r"(?:[A-Za-z0-9+/]{80,}={0,2}|\b(?:instruction|prompt|command)\b)",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
)


class CuratorError(RuntimeError):
    """A user-facing, safely reportable curator failure."""


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def iso_now() -> str:
    return utc_now().isoformat()


def parse_iso(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.UTC)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def app_support_dir() -> Path:
    override = os.environ.get("KAIS_CURATOR_STATE_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return Path.home() / "Library" / "Application Support" / "Kais Learning Curator"


def state_db_path() -> Path:
    return app_support_dir() / "state.sqlite3"


def local_work_dir() -> Path:
    return project_root() / ".curation" / "work"


def ensure_runtime_dirs() -> None:
    app_support_dir().mkdir(parents=True, exist_ok=True, mode=0o700)


def configure_logging() -> None:
    ensure_runtime_dirs()
    handler = RotatingFileHandler(
        app_support_dir() / "curator.log", maxBytes=1_000_000, backupCount=3
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def run_command(
    argv: list[str], *, input_text: str | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        argv,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    if check and completed.returncode != 0:
        message = sanitize_text(completed.stderr or completed.stdout, 2_000)
        raise CuratorError(f"Command failed ({argv[0]}): {message}")
    return completed


def assert_repository_clean() -> None:
    completed = run_command(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"], check=False
    )
    if completed.returncode != 0:
        raise CuratorError("Could not verify repository integrity")
    dirty = [line for line in completed.stdout.splitlines() if line.strip()]
    if dirty:
        raise CuratorError(
            "Repository has changes outside the ignored review workspace; "
            "curation is disabled until the checkout is clean"
        )
    assert_no_sensitive_files_tracked()


def sensitive_tracked_paths(paths: Iterable[str]) -> list[str]:
    blocked: list[str] = []
    for value in paths:
        path = Path(value)
        name = path.name.lower()
        normalized = value.replace("\\", "/")
        if (
            normalized.startswith(".curation/")
            or ((name == ".env" or name.startswith(".env.")) and name != ".env.example")
            or name.endswith((".sqlite3", ".sqlite3-shm", ".sqlite3-wal"))
            or name.startswith("curator.log")
            or name == "telegram-config.json"
        ):
            blocked.append(value)
    return sorted(blocked)


def assert_no_sensitive_files_tracked() -> None:
    completed = run_command(["git", "ls-files", "-z"], check=False)
    if completed.returncode != 0:
        raise CuratorError("Could not audit tracked runtime data")
    blocked = sensitive_tracked_paths(
        path for path in completed.stdout.split("\0") if path
    )
    if blocked:
        raise CuratorError(
            "Sensitive or runtime data is tracked by Git: " + ", ".join(blocked)
        )


def sanitize_text(value: Any, limit: int) -> str:
    text = "" if value is None else str(value)
    text = HTML_COMMENT_RE.sub("", text)
    text = CONTROL_RE.sub("", text)
    text = INVISIBLE_RE.sub("", text)
    text = unicodedata.normalize("NFKC", text)
    return text[:limit].strip()


def detect_prompt_injection(value: Any) -> list[str]:
    """Return deterministic indicators without interpreting untrusted content."""
    raw = "" if value is None else str(value)
    normalized = unicodedata.normalize("NFKC", raw)
    signals: set[str] = set()
    if INVISIBLE_RE.search(raw):
        signals.add("invisible_or_bidirectional_unicode")
    if CONTROL_RE.search(raw):
        signals.add("control_characters")
    for name, pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(normalized):
            signals.add(name)
    comments = HTML_COMMENT_RE.findall(normalized)
    if comments and any(
        pattern.search(comment)
        for comment in comments
        for _, pattern in PROMPT_INJECTION_PATTERNS
    ):
        signals.add("hidden_html_comment")
    return sorted(signals)


def merged_injection_signals(*values: Any) -> list[str]:
    return sorted(
        {signal for value in values for signal in detect_prompt_injection(value)}
    )


def safe_inline_text(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", sanitize_text(value, limit)).strip()


def safe_github_text(value: Any, limit: int) -> str:
    return safe_inline_text(value, limit).replace("@", "@\u200b").replace("#", "＃")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_url(value: str) -> str:
    parsed = parse.urlsplit(value.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    netloc = host
    if port and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        netloc = f"{host}:{port}"
    path = parsed.path.rstrip("/") or "/"
    query_pairs = [
        (key, val)
        for key, val in parse.parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
        and key.lower() not in {"ref", "source", "campaign"}
    ]
    query = parse.urlencode(sorted(query_pairs))
    return parse.urlunsplit((scheme, netloc, path, query, ""))


def is_public_http_url(value: str) -> bool:
    try:
        if CONTROL_RE.search(value) or INVISIBLE_RE.search(value):
            return False
        parsed = parse.urlsplit(value)
        scheme = parsed.scheme.lower()
        if (
            scheme not in {"http", "https"}
            or not parsed.hostname
            or not parsed.hostname.isascii()
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in {None, 80, 443}
        ):
            return False
        host = parsed.hostname.lower()
        if host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
            return False
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return True
        return address.is_global
    except (TypeError, ValueError):
        return False


def extract_urls(value: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in URL_RE.findall(value):
        cleaned = match.rstrip(".,;:!?'")
        if is_public_http_url(cleaned):
            normalized = normalize_url(cleaned)
            if normalized not in seen:
                seen.add(normalized)
                found.append(cleaned)
    return found


def extract_url_occurrences(value: str) -> list[str]:
    found: list[str] = []
    for match in URL_RE.findall(value):
        cleaned = match.rstrip(".,;:!?'")
        if is_public_http_url(cleaned):
            found.append(cleaned)
    return found


def github_slug(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value).lower().strip()
    value = re.sub(r"[^\w\- ]", "", value, flags=re.UNICODE)
    return re.sub(r"\s+", "-", value)


def readme_anchors(readme: str) -> set[str]:
    anchors = set(re.findall(r'<a\s+id="([^"]+)"\s*></a>', readme))
    counts: dict[str, int] = {}
    for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", readme, re.MULTILINE):
        base = github_slug(match.group(1))
        count = counts.get(base, 0)
        anchors.add(base if count == 0 else f"{base}-{count}")
        counts[base] = count + 1
    return anchors


def resource_directory_urls(readme: str) -> list[str]:
    marker = "## 9. Resource Directory"
    if marker not in readme:
        directory_match = re.search(
            r"^##\s+\d+\.\s+Resource Directory.*$", readme, re.MULTILINE
        )
        if not directory_match:
            return []
        start = directory_match.start()
    else:
        start = readme.index(marker)
    following = re.search(r"^##\s+", readme[start + 3 :], re.MULTILINE)
    end = len(readme) if not following else start + 3 + following.start()
    return extract_urls(readme[start:end])


def changed_line_count(base: str, candidate: str) -> int:
    count = 0
    for line in difflib.ndiff(base.splitlines(), candidate.splitlines()):
        if line.startswith(("+ ", "- ")):
            count += 1
    return count


def added_lines(base: str, candidate: str) -> str:
    return "\n".join(
        line[2:]
        for line in difflib.ndiff(base.splitlines(), candidate.splitlines())
        if line.startswith("+ ")
    )


class ResourceHTMLParser(HTMLParser):
    """Extract bounded display metadata without preserving executable markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.description = ""
        self.text_parts: list[str] = []
        self._title_depth = 0
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lowered = tag.lower()
        if lowered in {"script", "style", "template", "noscript", "svg", "form"}:
            self._ignored_depth += 1
        if lowered == "title":
            self._title_depth += 1
        if lowered == "meta" and not self.description:
            attributes = {key.lower(): value or "" for key, value in attrs}
            name = (attributes.get("name") or attributes.get("property")).lower()
            if name in {"description", "og:description", "twitter:description"}:
                self.description = safe_inline_text(attributes.get("content"), 500)

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered == "title" and self._title_depth:
            self._title_depth -= 1
        if (
            lowered in {"script", "style", "template", "noscript", "svg", "form"}
            and self._ignored_depth
        ):
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        cleaned = safe_inline_text(data, 1_000)
        if not cleaned:
            return
        if self._title_depth:
            self.title_parts.append(cleaned)
        if sum(len(part) for part in self.text_parts) < 2_000:
            self.text_parts.append(cleaned)


def public_addresses(host: str, port: int) -> list[str]:
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise CuratorError("Resource hostname did not resolve") from exc
    addresses = sorted({record[4][0] for record in records})
    if not addresses:
        raise CuratorError("Resource hostname did not resolve")
    for address in addresses:
        parsed = ipaddress.ip_address(address)
        if not parsed.is_global:
            raise CuratorError("Resource hostname resolves to a non-public address")
    return addresses


def curl_fetch_once(url: str) -> tuple[int, dict[str, str], bytes]:
    parsed = parse.urlsplit(url)
    if not is_public_http_url(url) or not parsed.hostname:
        raise CuratorError("Resource URL is not safe for inspection")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    address = public_addresses(parsed.hostname, port)[0]
    pinned_address = f"[{address}]" if ":" in address else address
    with tempfile.TemporaryDirectory(prefix="kais-curator-fetch-") as temp_name:
        temp = Path(temp_name)
        headers_path = temp / "headers"
        body_path = temp / "body"
        completed = subprocess.run(
            [
                "/usr/bin/curl",
                "--disable",
                "--silent",
                "--show-error",
                "--noproxy",
                "*",
                "--proto",
                "=http,https",
                "--connect-timeout",
                "5",
                "--max-time",
                "15",
                "--max-filesize",
                str(MAX_RESOURCE_BYTES),
                "--user-agent",
                "KaisLearningCurator/1.0 (+https://github.com/kaisdewani/kais-learning-resources)",
                "--header",
                "Accept: text/html,text/plain,application/xhtml+xml;q=0.9,*/*;q=0.1",
                "--resolve",
                f"{parsed.hostname}:{port}:{pinned_address}",
                "--dump-header",
                str(headers_path),
                "--output",
                str(body_path),
                url,
            ],
            capture_output=True,
            check=False,
        )
        if completed.returncode != 0:
            message = sanitize_text(completed.stderr.decode("utf-8", "replace"), 500)
            raise CuratorError(f"Resource inspection failed: {message}")
        body = body_path.read_bytes()
        if len(body) > MAX_RESOURCE_BYTES:
            raise CuratorError("Resource exceeds the inspection size limit")
        header_text = headers_path.read_text(encoding="iso-8859-1")
    blocks = [block for block in re.split(r"\r?\n\r?\n", header_text) if block]
    final_block = blocks[-1] if blocks else ""
    lines = final_block.splitlines()
    status_match = re.match(r"HTTP/\S+\s+(\d{3})", lines[0] if lines else "")
    if not status_match:
        raise CuratorError("Resource returned an invalid HTTP response")
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()
    return int(status_match.group(1)), headers, body


def inspect_resource(url: str) -> dict[str, Any]:
    current = url
    redirect_chain: list[str] = []
    for _ in range(MAX_RESOURCE_REDIRECTS + 1):
        status, headers, body = curl_fetch_once(current)
        if status in {301, 302, 303, 307, 308}:
            location = headers.get("location")
            if not location:
                raise CuratorError("Resource redirect omitted its destination")
            next_url = parse.urljoin(current, location)
            if not is_public_http_url(next_url):
                raise CuratorError("Resource redirects to a non-public destination")
            if (
                parse.urlsplit(current).scheme.lower() == "https"
                and parse.urlsplit(next_url).scheme.lower() != "https"
            ):
                raise CuratorError("Resource redirect attempts an HTTPS downgrade")
            redirect_chain.append(next_url)
            current = next_url
            continue
        if status < 200 or status >= 300:
            raise CuratorError(f"Resource returned HTTP {status}")
        content_type = headers.get("content-type", "").split(";", 1)[0].lower()
        if content_type not in {"text/html", "text/plain", "application/xhtml+xml"}:
            return {
                "status": "unsupported_content",
                "requested_url": url,
                "final_url": current,
                "http_status": status,
                "content_type": content_type or "unknown",
                "redirect_chain": redirect_chain,
                "sha256": hashlib.sha256(body).hexdigest(),
                "prompt_injection_signals": [],
                "title": "",
                "description": "",
                "untrusted_excerpt": "",
            }
        decoded = body.decode("utf-8", "replace")
        signals = detect_prompt_injection(decoded)
        if content_type in {"text/html", "application/xhtml+xml"}:
            parser = ResourceHTMLParser()
            parser.feed(decoded)
            title = safe_inline_text(" ".join(parser.title_parts), 300)
            description = parser.description
            excerpt = safe_inline_text(" ".join(parser.text_parts), 1_200)
        else:
            title = ""
            description = ""
            excerpt = safe_inline_text(decoded, 1_200)
        return {
            "status": "verified",
            "requested_url": url,
            "final_url": current,
            "http_status": status,
            "content_type": content_type,
            "redirect_chain": redirect_chain,
            "sha256": hashlib.sha256(body).hexdigest(),
            "prompt_injection_signals": signals,
            "title": title,
            "description": description,
            "untrusted_excerpt": excerpt,
        }
    raise CuratorError("Resource exceeded the redirect limit")


def inspect_candidate_urls(urls: list[str]) -> list[dict[str, Any]]:
    inspections: list[dict[str, Any]] = []
    for url in urls[:MAX_RESOURCE_URLS]:
        try:
            inspections.append(inspect_resource(url))
        except CuratorError as exc:
            inspections.append(
                {
                    "status": "failed",
                    "requested_url": url,
                    "error": sanitize_text(exc, 500),
                    "prompt_injection_signals": [],
                }
            )
    return inspections


def validate_readme(
    base: str,
    candidate: str,
    *,
    author: str | None = None,
    source_url: str | None = None,
    resource_url: str | None = None,
    placement_type: str | None = None,
) -> list[str]:
    errors: list[str] = []
    added_content_signals = detect_prompt_injection(added_lines(base, candidate))
    if added_content_signals:
        errors.append(
            "README additions contain prompt-injection indicators: "
            + ", ".join(added_content_signals)
        )
    headings = {
        match.group(1).strip().lower()
        for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", candidate, re.MULTILINE)
    }
    forbidden = sorted(
        heading
        for heading in headings
        if any(
            heading == blocked or heading.startswith(f"{blocked} ")
            for blocked in FORBIDDEN_HEADINGS
        )
    )
    if forbidden:
        errors.append(f"Forbidden contributor-specific heading: {', '.join(forbidden)}")

    attribution_count = candidate.count("<sub>Shared ")
    valid_attribution_count = sum(1 for _ in ATTRIBUTION_RE.finditer(candidate))
    if attribution_count != valid_attribution_count:
        errors.append(
            "Every contributor attribution must match the required safe HTML format"
        )

    numbers = [int(match.group(1)) for match in NUMBERED_HEADING_RE.finditer(candidate)]
    if numbers and numbers != list(range(1, len(numbers) + 1)):
        errors.append("Numbered level-two README sections must be sequential from 1")

    anchors = readme_anchors(candidate)
    missing = sorted(
        {
            target
            for target in MARKDOWN_LINK_RE.findall(candidate)
            if target not in anchors
        }
    )
    if missing:
        errors.append(f"Broken internal README anchors: {', '.join(missing)}")

    if changed_line_count(base, candidate) > MAX_CHANGED_LINES:
        errors.append(f"README proposal changes more than {MAX_CHANGED_LINES} lines")

    if author and source_url:
        source_kind = "PR" if "/pull/" in source_url else "issue"
        expected = (
            f'<sub>Shared by <a href="https://github.com/{author}">@{author}</a> '
            f'via <a href="{source_url}">{source_kind} #{source_url.rstrip("/").split("/")[-1]}</a>.</sub>'
        )
        if candidate.count(expected) < 2:
            errors.append(
                "Contributor attribution must appear beside the woven content and directory row"
            )
        if not ATTRIBUTION_RE.search(candidate):
            errors.append(
                "Contributor attribution does not match the required safe HTML format"
            )

    if resource_url:
        normalized = normalize_url(resource_url)
        candidate_matches = [
            url
            for url in extract_url_occurrences(candidate)
            if normalize_url(url) == normalized
        ]
        if len(candidate_matches) < 2:
            errors.append(
                "Resource URL must appear in woven content and the Resource Directory"
            )
        base_directory = [normalize_url(url) for url in resource_directory_urls(base)]
        if normalized in base_directory:
            errors.append("Resource already exists in the Resource Directory")

    if placement_type:
        base_sections = NUMBERED_HEADING_RE.findall(base)
        candidate_sections = NUMBERED_HEADING_RE.findall(candidate)
        added = len(candidate_sections) - len(base_sections)
        if placement_type == "existing_topic" and added != 0:
            errors.append(
                "Existing-topic contributions may not create a new numbered section"
            )
        if placement_type == "new_topic" and added != 1:
            errors.append(
                "New-topic contributions must create exactly one numbered section"
            )
        if placement_type not in {"existing_topic", "new_topic"}:
            errors.append("placement_type must be existing_topic or new_topic")

    return errors


class StateStore:
    def __init__(self, path: Path | None = None) -> None:
        ensure_runtime_dirs()
        self.path = path or state_db_path()
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                source_type TEXT NOT NULL,
                number INTEGER NOT NULL,
                revision TEXT NOT NULL,
                status TEXT NOT NULL,
                lease_until TEXT,
                item_json TEXT,
                factual_json TEXT,
                editorial_json TEXT,
                pr_number INTEGER,
                pr_head_sha TEXT,
                telegram_message_id INTEGER,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (source_type, number)
            );
            CREATE TABLE IF NOT EXISTS callbacks (
                nonce TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                source_type TEXT NOT NULL,
                number INTEGER NOT NULL,
                revision TEXT NOT NULL,
                pr_number INTEGER,
                pr_head_sha TEXT,
                expires_at TEXT NOT NULL,
                used_at TEXT
            );
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        review_columns = {
            row[1] for row in self.connection.execute("PRAGMA table_info(reviews)")
        }
        if "item_json" not in review_columns:
            self.connection.execute("ALTER TABLE reviews ADD COLUMN item_json TEXT")
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def config_get(self, key: str) -> str | None:
        row = self.connection.execute(
            "SELECT value FROM config WHERE key = ?", (key,)
        ).fetchone()
        return None if row is None else str(row["value"])

    def config_set(self, key: str, value: str) -> None:
        self.connection.execute(
            "INSERT INTO config(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        self.connection.commit()

    def review(self, source_type: str, number: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM reviews WHERE source_type = ? AND number = ?",
            (source_type, number),
        ).fetchone()

    def is_pending(self, item: dict[str, Any]) -> bool:
        row = self.review(item["source_type"], item["number"])
        if row is None or row["revision"] != item["revision"]:
            return True
        if row["status"] in {"pending", "recheck", "error"}:
            return True
        if row["status"] == "reviewing" and row["lease_until"]:
            return parse_iso(row["lease_until"]) <= utc_now()
        return False

    def lease(self, item: dict[str, Any]) -> None:
        lease_until = (utc_now() + dt.timedelta(minutes=LEASE_MINUTES)).isoformat()
        self.connection.execute(
            """
            INSERT INTO reviews(source_type, number, revision, status, lease_until, item_json, updated_at)
            VALUES(?, ?, ?, 'reviewing', ?, ?, ?)
            ON CONFLICT(source_type, number) DO UPDATE SET
                revision = excluded.revision,
                status = 'reviewing',
                lease_until = excluded.lease_until,
                item_json = excluded.item_json,
                factual_json = NULL,
                editorial_json = NULL,
                pr_number = NULL,
                pr_head_sha = NULL,
                telegram_message_id = NULL,
                updated_at = excluded.updated_at
            """,
            (
                item["source_type"],
                item["number"],
                item["revision"],
                lease_until,
                json.dumps(item, sort_keys=True),
                iso_now(),
            ),
        )
        self.connection.commit()

    def complete(
        self,
        item: dict[str, Any],
        *,
        status: str,
        factual: dict[str, Any],
        editorial: dict[str, Any],
        pr_number: int | None,
        pr_head_sha: str | None,
        telegram_message_id: int | None,
    ) -> None:
        self.connection.execute(
            """
            UPDATE reviews SET status = ?, lease_until = NULL, factual_json = ?,
                editorial_json = ?, pr_number = ?, pr_head_sha = ?,
                telegram_message_id = ?, updated_at = ?
            WHERE source_type = ? AND number = ? AND revision = ?
            """,
            (
                status,
                json.dumps(factual, sort_keys=True),
                json.dumps(editorial, sort_keys=True),
                pr_number,
                pr_head_sha,
                telegram_message_id,
                iso_now(),
                item["source_type"],
                item["number"],
                item["revision"],
            ),
        )
        self.connection.commit()

    def create_callback(
        self,
        action: str,
        item: dict[str, Any],
        *,
        pr_number: int | None = None,
        pr_head_sha: str | None = None,
    ) -> str:
        nonce = secrets.token_urlsafe(12)
        expires = (utc_now() + dt.timedelta(days=CALLBACK_TTL_DAYS)).isoformat()
        self.connection.execute(
            """
            INSERT INTO callbacks(nonce, action, source_type, number, revision,
                pr_number, pr_head_sha, expires_at)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nonce,
                action,
                item["source_type"],
                item["number"],
                item["revision"],
                pr_number,
                pr_head_sha,
                expires,
            ),
        )
        self.connection.commit()
        return nonce

    def callback(self, nonce: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM callbacks WHERE nonce = ?", (nonce,)
        ).fetchone()

    def use_callback(self, nonce: str) -> None:
        self.connection.execute(
            "UPDATE callbacks SET used_at = ? WHERE nonce = ? AND used_at IS NULL",
            (iso_now(), nonce),
        )
        self.connection.commit()

    def queue_recheck(self, source_type: str, number: int) -> None:
        self.connection.execute(
            "UPDATE reviews SET status = 'recheck', lease_until = NULL, updated_at = ? "
            "WHERE source_type = ? AND number = ?",
            (iso_now(), source_type, number),
        )
        self.connection.commit()


class GitHubClient:
    def __init__(self, repository: str = DEFAULT_REPOSITORY) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise CuratorError("Invalid GitHub repository name")
        self.repository = repository

    def api(
        self,
        endpoint: str,
        *,
        method: str = "GET",
        fields: dict[str, Any] | None = None,
        allow_not_found: bool = False,
    ) -> Any:
        argv = ["gh", "api", endpoint, "--method", method]
        input_text = None
        if fields is not None:
            argv.extend(["--input", "-"])
            input_text = json.dumps(fields)
        completed = run_command(argv, input_text=input_text, check=False)
        if (
            allow_not_found
            and completed.returncode != 0
            and "HTTP 404" in completed.stderr
        ):
            return None
        if completed.returncode != 0:
            raise CuratorError(
                sanitize_text(completed.stderr or completed.stdout, 2_000)
            )
        if not completed.stdout.strip():
            return None
        return json.loads(completed.stdout)

    def issues(self) -> list[dict[str, Any]]:
        payload = self.api(f"repos/{self.repository}/issues?state=open&per_page=100")
        return [item for item in payload if "pull_request" not in item]

    def pulls(self) -> list[dict[str, Any]]:
        return self.api(f"repos/{self.repository}/pulls?state=open&per_page=100")

    def pull(self, number: int) -> dict[str, Any]:
        return self.api(f"repos/{self.repository}/pulls/{number}")

    def pull_files(self, number: int) -> list[dict[str, Any]]:
        return self.api(f"repos/{self.repository}/pulls/{number}/files?per_page=100")

    def file_content(self, repo: str, path: str, ref: str) -> tuple[str, str]:
        encoded_ref = parse.quote(ref, safe="")
        payload = self.api(f"repos/{repo}/contents/{path}?ref={encoded_ref}")
        if not isinstance(payload, dict) or payload.get("encoding") != "base64":
            raise CuratorError(f"Could not read {path} at {repo}@{ref}")
        content = base64.b64decode(payload["content"]).decode("utf-8")
        return content, str(payload["sha"])

    def main_readme(self) -> tuple[str, str, str]:
        ref = self.api(f"repos/{self.repository}/git/ref/heads/{DEFAULT_BRANCH}")
        commit_sha = str(ref["object"]["sha"])
        readme, blob_sha = self.file_content(
            self.repository, "README.md", DEFAULT_BRANCH
        )
        return readme, blob_sha, commit_sha

    def build_items(self) -> list[dict[str, Any]]:
        base_readme, base_blob_sha, base_commit_sha = self.main_readme()
        items: list[dict[str, Any]] = []
        for issue in self.issues():
            raw_title = issue.get("title")
            raw_body = issue.get("body")
            title = sanitize_text(raw_title, 300)
            body = sanitize_text(raw_body, MAX_BODY_CHARS)
            input_signals = merged_injection_signals(raw_title, raw_body)
            revision = sha256_text(
                "\n".join([str(issue.get("updated_at", "")), title, body])
            )
            items.append(
                {
                    "schema_version": 1,
                    "source_type": "issue",
                    "number": int(issue["number"]),
                    "revision": revision,
                    "source_url": issue["html_url"],
                    "created_at": issue["created_at"],
                    "updated_at": issue["updated_at"],
                    "author": issue["user"]["login"],
                    "author_profile": issue["user"]["html_url"],
                    "title": title,
                    "body": body,
                    "candidate_urls": extract_urls(f"{title}\n{body}"),
                    "prompt_injection_signals": input_signals,
                    "boundary_signals": [],
                    "base_readme_sha": base_blob_sha,
                    "base_commit_sha": base_commit_sha,
                    "changed_files": [],
                }
            )
        for pull in self.pulls():
            number = int(pull["number"])
            full = self.pull(number)
            if full["head"]["repo"]["full_name"] == self.repository and str(
                full["head"]["ref"]
            ).startswith(AUTOMATION_BRANCH_PREFIX):
                continue
            files = self.pull_files(number)
            raw_title = full.get("title")
            raw_body = full.get("body")
            title = sanitize_text(raw_title, 300)
            body = sanitize_text(raw_body, MAX_BODY_CHARS)
            patches = []
            raw_patches: list[str] = []
            raw_filenames: list[str] = []
            patch_chars = 0
            boundary_signals: set[str] = set()
            for file in files:
                raw_patch = str(file.get("patch") or "")
                raw_filename = str(file.get("filename") or "")
                remaining = max(0, MAX_TOTAL_PATCH_CHARS - patch_chars)
                bounded_patch = raw_patch[:remaining]
                patch_chars += len(bounded_patch)
                if len(raw_patch) > remaining:
                    boundary_signals.add("oversized_pr_patch")
                raw_patches.append(bounded_patch)
                raw_filenames.append(raw_filename)
                patches.append(
                    {
                        "filename": sanitize_text(raw_filename, 500),
                        "status": file.get("status"),
                        "additions": file.get("additions", 0),
                        "deletions": file.get("deletions", 0),
                        "patch": sanitize_text(
                            bounded_patch,
                            min(MAX_PATCH_CHARS, remaining),
                        ),
                    }
                )
            if (
                int(full["changed_files"]) != len(files)
                or len(files) != 1
                or raw_filenames != ["README.md"]
            ):
                boundary_signals.add("non_readme_pr_changes")
            input_signals = merged_injection_signals(
                raw_title, raw_body, *raw_filenames, *raw_patches
            )
            revision = sha256_text(
                json.dumps(
                    {
                        "head_sha": full["head"]["sha"],
                        "updated_at": full["updated_at"],
                        "title": title,
                        "body": body,
                        "files": patches,
                    },
                    sort_keys=True,
                )
            )
            items.append(
                {
                    "schema_version": 1,
                    "source_type": "pr",
                    "number": number,
                    "revision": revision,
                    "source_url": full["html_url"],
                    "created_at": full["created_at"],
                    "updated_at": full["updated_at"],
                    "author": full["user"]["login"],
                    "author_profile": full["user"]["html_url"],
                    "title": title,
                    "body": body,
                    "candidate_urls": extract_urls(
                        f"{title}\n{body}\n" + "\n".join(p["patch"] for p in patches)
                    ),
                    "prompt_injection_signals": input_signals,
                    "boundary_signals": sorted(boundary_signals),
                    "base_readme_sha": base_blob_sha,
                    "base_commit_sha": base_commit_sha,
                    "head_repository": full["head"]["repo"]["full_name"],
                    "head_sha": full["head"]["sha"],
                    "base_ref": full["base"]["ref"],
                    "draft": bool(full["draft"]),
                    "changed_file_count": int(full["changed_files"]),
                    "changed_files": patches,
                }
            )
        return sorted(
            items,
            key=lambda item: (item["created_at"], item["source_type"], item["number"]),
        )

    def current_item(self, source_type: str, number: int) -> dict[str, Any] | None:
        for item in self.build_items():
            if item["source_type"] == source_type and item["number"] == number:
                return item
        return None

    def create_or_update_issue_pr(
        self,
        item: dict[str, Any],
        candidate_readme: str,
        factual: dict[str, Any],
        editorial: dict[str, Any],
    ) -> tuple[int, str, str]:
        branch = f"{AUTOMATION_BRANCH_PREFIX}{item['number']}"
        _, blob_sha, main_commit = self.main_readme()
        if blob_sha != item["base_readme_sha"]:
            raise CuratorError("main README changed after review; run Recheck")

        ref_endpoint = (
            f"repos/{self.repository}/git/ref/heads/{parse.quote(branch, safe='')}"
        )
        existing_ref = self.api(ref_endpoint, allow_not_found=True)
        if existing_ref is None:
            self.api(
                f"repos/{self.repository}/git/refs",
                method="POST",
                fields={"ref": f"refs/heads/{branch}", "sha": main_commit},
            )
        else:
            self.api(
                f"repos/{self.repository}/git/refs/heads/{parse.quote(branch, safe='')}",
                method="PATCH",
                fields={"sha": main_commit, "force": True},
            )

        resource_title = safe_inline_text(factual["resource_title"], 120)
        encoded = base64.b64encode(candidate_readme.encode("utf-8")).decode("ascii")
        update = self.api(
            f"repos/{self.repository}/contents/README.md",
            method="PUT",
            fields={
                "message": f"Add {resource_title} shared in #{item['number']}",
                "content": encoded,
                "branch": branch,
                "sha": blob_sha,
            },
        )
        head_sha = str(update["commit"]["sha"])

        open_pulls = self.api(
            f"repos/{self.repository}/pulls?state=open&head={self.repository.split('/')[0]}:{parse.quote(branch, safe='')}&per_page=10"
        )
        if open_pulls:
            pr = open_pulls[0]
        else:
            title = f"Add {resource_title}"
            body = (
                "## Two-round curation\n\n"
                f"- **Shared by:** [@{item['author']}]({item['author_profile']})\n"
                f"- **Original issue:** [#{item['number']}]({item['source_url']})\n"
                f"- **Placement:** {safe_github_text(editorial['readme_path'], 500)}\n"
                f"- **Factual review:** {safe_github_text(factual['summary'], 800)}\n"
                f"- **Editorial review:** {safe_github_text(editorial['why_it_belongs'], 800)}\n\n"
                f"Closes #{item['number']}"
            )
            pr = self.api(
                f"repos/{self.repository}/pulls",
                method="POST",
                fields={
                    "title": title,
                    "head": branch,
                    "base": DEFAULT_BRANCH,
                    "body": body,
                },
            )
        return int(pr["number"]), head_sha, str(pr["html_url"])

    def check_runs(self, sha: str) -> list[dict[str, Any]]:
        payload = self.api(
            f"repos/{self.repository}/commits/{sha}/check-runs?per_page=100"
        )
        return list(payload.get("check_runs", []))

    def merge_reviewed_pr(
        self,
        number: int,
        expected_sha: str,
        resource_url: str,
        source_item: dict[str, Any] | None = None,
        placement_type: str | None = None,
    ) -> str:
        pr = self.pull(number)
        if pr["state"] != "open":
            raise CuratorError("PR is no longer open")
        if pr["base"]["ref"] != DEFAULT_BRANCH:
            raise CuratorError("PR no longer targets main")
        if pr["head"]["sha"] != expected_sha:
            raise CuratorError("PR changed after review; run Recheck")
        if pr.get("draft"):
            raise CuratorError("Draft PR cannot be merged")
        files = self.pull_files(number)
        if int(pr.get("changed_files", len(files))) != len(files):
            raise CuratorError("PR file list exceeds the bounded review limit")
        if [file["filename"] for file in files] != ["README.md"]:
            raise CuratorError("Telegram approval is restricted to README-only PRs")
        if pr.get("mergeable") is not True or pr.get("mergeable_state") not in {
            "clean",
            "unstable",
        }:
            raise CuratorError("GitHub does not currently report the PR as mergeable")

        runs = self.check_runs(expected_sha)
        validator_runs = [
            run for run in runs if run.get("name") == "curation-validation"
        ]
        if not validator_runs or validator_runs[-1].get("conclusion") != "success":
            raise CuratorError("The curation-validation check has not succeeded")
        if any(
            run.get("status") != "completed" or run.get("conclusion") != "success"
            for run in runs
        ):
            raise CuratorError("One or more GitHub checks are pending or unsuccessful")

        main_readme, _, _ = self.main_readme()
        if source_item is not None:
            candidate_readme, _ = self.file_content(
                pr["head"]["repo"]["full_name"], "README.md", expected_sha
            )
            validation_errors = validate_readme(
                main_readme,
                candidate_readme,
                author=str(source_item["author"]),
                source_url=str(source_item["source_url"]),
                resource_url=resource_url,
                placement_type=placement_type,
            )
            if validation_errors:
                raise CuratorError(
                    "README no longer matches the reviewed proposal: "
                    + "; ".join(validation_errors)
                )
        normalized = normalize_url(resource_url)
        if normalized in {
            normalize_url(url) for url in resource_directory_urls(main_readme)
        }:
            raise CuratorError("Resource became a duplicate after review")
        if source_item is not None:
            reviewed_inspection = resource_inspection(source_item, resource_url)
            if (
                reviewed_inspection is None
                or reviewed_inspection.get("status") != "verified"
                or not reviewed_inspection.get("sha256")
            ):
                raise CuratorError("Reviewed resource inspection is unavailable")
            live_inspection = inspect_resource(resource_url)
            if live_inspection.get("status") != "verified" or live_inspection.get(
                "prompt_injection_signals"
            ):
                raise CuratorError("Resource no longer passes security inspection")
            if live_inspection.get("sha256") != reviewed_inspection.get("sha256"):
                raise CuratorError("Resource content changed after review; run Recheck")

        run_command(
            [
                "gh",
                "pr",
                "merge",
                str(number),
                "--repo",
                self.repository,
                "--squash",
                "--match-head-commit",
                expected_sha,
            ]
        )
        merged = self.pull(number)
        merge_sha = merged.get("merge_commit_sha")
        if not merge_sha:
            raise CuratorError("GitHub did not return a merge commit SHA")
        branch = pr["head"]["ref"]
        if (
            branch.startswith(AUTOMATION_BRANCH_PREFIX)
            and pr["head"]["repo"]["full_name"] == self.repository
        ):
            self.api(
                f"repos/{self.repository}/git/refs/heads/{parse.quote(branch, safe='')}",
                method="DELETE",
                allow_not_found=True,
            )
        return str(merge_sha)


class TelegramClient:
    def __init__(self, token: str) -> None:
        if not re.fullmatch(r"\d+:[A-Za-z0-9_-]{20,}", token):
            raise CuratorError("Telegram bot token has an invalid shape")
        self.base_url = f"https://api.telegram.org/bot{token}/"

    def call(
        self, method: str, payload: dict[str, Any] | None = None, timeout: int = 35
    ) -> Any:
        data = json.dumps(payload or {}).encode("utf-8")
        req = request.Request(
            self.base_url + method,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=timeout) as response:
                parsed = json.loads(response.read().decode("utf-8"))
        except (error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise CuratorError(
                f"Telegram request failed: {type(exc).__name__}"
            ) from exc
        if not parsed.get("ok"):
            raise CuratorError(
                f"Telegram rejected {method}: {sanitize_text(parsed.get('description'), 500)}"
            )
        return parsed.get("result")

    def send_message(
        self, chat_id: int, text: str, keyboard: list[list[dict[str, str]]]
    ) -> dict[str, Any]:
        return self.call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": {"inline_keyboard": keyboard},
            },
        )

    def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        keyboard: list[list[dict[str, str]]] | None = None,
    ) -> None:
        self.call(
            "editMessageText",
            {
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": {"inline_keyboard": keyboard or []},
            },
        )


def keychain_token() -> str:
    completed = run_command(
        [
            "/usr/bin/security",
            "find-generic-password",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
            "-w",
        ],
        check=False,
    )
    if completed.returncode != 0 or not completed.stdout.strip():
        raise CuratorError("Telegram bot token is not configured in macOS Keychain")
    return completed.stdout.strip()


def telegram_runtime(store: StateStore) -> tuple[TelegramClient, int, int]:
    chat = store.config_get("telegram_chat_id")
    user = store.config_get("telegram_user_id")
    if chat is None or user is None:
        raise CuratorError("Telegram private chat is not configured")
    return TelegramClient(keychain_token()), int(chat), int(user)


def review_verdict(document: dict[str, Any], allowed: set[str]) -> str:
    verdict = document.get("verdict")
    if verdict not in allowed:
        raise CuratorError(f"Invalid review verdict: {verdict}")
    return str(verdict)


def validate_factual(document: dict[str, Any], item: dict[str, Any]) -> None:
    required = {
        "schema_version",
        "source_revision",
        "verdict",
        "resource_title",
        "resource_url",
        "summary",
        "relevance",
        "evidence",
        "safety_notes",
        "prompt_injection_assessment",
    }
    missing = sorted(required - document.keys())
    if missing:
        raise CuratorError(f"Factual review is missing: {', '.join(missing)}")
    if (
        document["schema_version"] != 1
        or document["source_revision"] != item["revision"]
    ):
        raise CuratorError("Factual review revision does not match the source")
    review_verdict(document, {"accept", "needs_information", "duplicate", "reject"})
    if not isinstance(document["evidence"], list) or len(document["evidence"]) > 10:
        raise CuratorError("Factual evidence must be a list with at most ten entries")
    if document["prompt_injection_assessment"] not in {
        "none_detected",
        "detected_manual_review",
        "inspection_unavailable",
    }:
        raise CuratorError("Invalid prompt_injection_assessment")
    if document["verdict"] == "accept":
        if not is_public_http_url(str(document["resource_url"])):
            raise CuratorError("Accepted resource URL is not a public HTTP(S) URL")
        candidates = {normalize_url(url) for url in item["candidate_urls"]}
        if normalize_url(str(document["resource_url"])) not in candidates:
            raise CuratorError("Accepted resource URL must come from the issue or PR")


def resource_inspection(
    item: dict[str, Any], resource_url: str
) -> dict[str, Any] | None:
    try:
        normalized = normalize_url(resource_url)
    except (TypeError, ValueError):
        return None
    for inspection in item.get("resource_inspections", []):
        requested = str(inspection.get("requested_url", ""))
        try:
            if requested and normalize_url(requested) == normalized:
                return inspection
        except (TypeError, ValueError):
            continue
    return None


def deterministic_review_override(
    item: dict[str, Any], factual: dict[str, Any]
) -> tuple[str | None, list[str]]:
    input_signals = [str(signal) for signal in item.get("prompt_injection_signals", [])]
    boundary_signals = [str(signal) for signal in item.get("boundary_signals", [])]
    if input_signals or boundary_signals:
        return "manual_review", sorted(set(input_signals + boundary_signals))
    inspection = resource_inspection(item, str(factual.get("resource_url", "")))
    if inspection is None or inspection.get("status") != "verified":
        return "needs_information", ["resource_inspection_unavailable"]
    resource_signals = [
        str(signal) for signal in inspection.get("prompt_injection_signals", [])
    ]
    if resource_signals:
        return "manual_review", resource_signals
    return None, []


def validate_editorial(document: dict[str, Any], item: dict[str, Any]) -> None:
    required = {
        "schema_version",
        "source_revision",
        "verdict",
        "placement_type",
        "readme_path",
        "why_it_belongs",
        "proposed_wording",
        "navigation_changes",
    }
    missing = sorted(required - document.keys())
    if missing:
        raise CuratorError(f"Editorial review is missing: {', '.join(missing)}")
    if (
        document["schema_version"] != 1
        or document["source_revision"] != item["revision"]
    ):
        raise CuratorError("Editorial review revision does not match the source")
    review_verdict(document, {"accept", "needs_information", "reject", "manual_review"})
    if document["placement_type"] not in {
        "existing_topic",
        "new_topic",
        "not_applicable",
    }:
        raise CuratorError("Invalid editorial placement_type")
    if (
        document["verdict"] == "accept"
        and document["placement_type"] == "not_applicable"
    ):
        raise CuratorError("Accepted editorial review requires a README placement")
    if not isinstance(document["navigation_changes"], list):
        raise CuratorError("navigation_changes must be a list")


def reconcile(factual: dict[str, Any], editorial: dict[str, Any]) -> str:
    factual_verdict = factual["verdict"]
    editorial_verdict = editorial["verdict"]
    if factual_verdict == "accept" and editorial_verdict == "accept":
        return "recommended"
    if factual_verdict == "duplicate":
        return "duplicate"
    if (
        factual_verdict == "needs_information"
        or editorial_verdict == "needs_information"
    ):
        return "needs_information"
    if editorial_verdict == "manual_review" or factual_verdict != editorial_verdict:
        return "manual_review"
    return "rejected"


def render_telegram_message(
    item: dict[str, Any],
    factual: dict[str, Any],
    editorial: dict[str, Any],
    status: str,
    *,
    pr_number: int | None = None,
) -> str:
    simulation = item["source_type"] == "simulation"
    labels = {
        "recommended": "RECOMMENDED",
        "duplicate": "DUPLICATE",
        "needs_information": "NEEDS INFORMATION",
        "manual_review": "MANUAL REVIEW",
        "rejected": "NOT RECOMMENDED",
    }
    source_label = (
        "PR"
        if item["source_type"] == "pr"
        else "Simulated issue" if simulation else "Issue"
    )
    placement = (
        editorial.get("placement_type", "not_applicable").replace("_", " ").title()
    )
    recommendation = (
        (
            f"Approve simulated squash-merge PR #{pr_number}"
            if simulation
            else f"Approve and squash-merge PR #{pr_number}"
        )
        if status == "recommended" and pr_number
        else labels[status].title()
    )
    _, risk_signals = deterministic_review_override(item, factual)
    injection_screen = (
        "⚠️ indicators detected (" + ", ".join(risk_signals) + "); approval disabled"
        if risk_signals and risk_signals != ["resource_inspection_unavailable"]
        else (
            "⚠️ resource inspection unavailable"
            if risk_signals
            else "✅ no deterministic indicators"
        )
    )
    message = "\n".join(
        [
            f"📚 <b>Contribution #{item['number']} — {labels[status]}</b>",
            "",
            f'<b>From:</b> <a href="{html.escape(item["author_profile"], quote=True)}">@{html.escape(item["author"])}</a>',
            f"<b>What it adds:</b> {html.escape(sanitize_text(factual.get('summary'), 500))}",
            f"<b>Why it belongs:</b> {html.escape(sanitize_text(editorial.get('why_it_belongs'), 500))}",
            "",
            f"<b>Placement type:</b> {html.escape(placement)}",
            f"<b>README path:</b> {html.escape(sanitize_text(editorial.get('readme_path'), 500))}",
            "",
            "<b>Proposed integrated wording:</b>",
            f"<i>{html.escape(sanitize_text(editorial.get('proposed_wording'), 900))}</i>",
            "",
            f"<b>Attribution:</b> Shared by @{html.escape(item['author'])} via {source_label} #{item['number']}",
            "",
            f"<b>Round 1:</b> {'✅' if factual.get('verdict') == 'accept' else '⚠️'} factual verification",
            f"<b>Round 2:</b> {'✅' if editorial.get('verdict') == 'accept' else '⚠️'} editorial integration",
            f"<b>Security screening:</b> {injection_screen}",
            "",
            f"<b>Recommendation:</b> {html.escape(recommendation)}",
        ]
    )
    if simulation:
        return (
            "🧪 <b>END-TO-END TEST MODE</b>\n"
            "No GitHub issue, PR, branch, or merge can be changed by this message.\n\n"
            + message
        )
    return message


def write_json(path: Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CuratorError(f"Invalid JSON file: {path}") from exc
    if not isinstance(payload, dict):
        raise CuratorError(f"Expected a JSON object: {path}")
    return payload


def expected_review_paths(item: dict[str, Any]) -> dict[str, Path]:
    work = (
        local_work_dir()
        / f"{item['source_type']}-{item['number']}-{item['revision'][:12]}"
    ).resolve()
    return {
        "item": work / "item.json",
        "base_readme": work / "base_readme.md",
        "candidate_readme": work / "candidate_readme.md",
        "factual": work / "factual_review.json",
        "editorial": work / "editorial_review.json",
    }


def assert_review_paths(args: argparse.Namespace, item: dict[str, Any]) -> None:
    expected = expected_review_paths(item)
    for argument, path in expected.items():
        if Path(getattr(args, argument)).resolve() != path:
            raise CuratorError(
                "Review files do not match the canonical leased workspace"
            )


@contextlib.contextmanager
def process_lock() -> Iterable[None]:
    ensure_runtime_dirs()
    lock_path = app_support_dir() / "curator.lock"
    with lock_path.open("w", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise CuratorError("Another curator process is already running") from exc
        yield


def command_next(args: argparse.Namespace) -> int:
    assert_repository_clean()
    github = GitHubClient(args.repository)
    store = StateStore()
    try:
        with process_lock():
            items = [item for item in github.build_items() if store.is_pending(item)]
            if args.source_type and args.number:
                items = [
                    item
                    for item in items
                    if item["source_type"] == args.source_type
                    and item["number"] == args.number
                ]
            if not items:
                print(json.dumps({"pending": False}))
                return 0
            item = items[0]
            if len(item["candidate_urls"]) > MAX_RESOURCE_URLS:
                item["boundary_signals"] = sorted(
                    set(item.get("boundary_signals", [])) | {"excessive_resource_urls"}
                )
            if item.get("prompt_injection_signals") or item.get("boundary_signals"):
                item["resource_inspections"] = []
            else:
                item["resource_inspections"] = inspect_candidate_urls(
                    item["candidate_urls"]
                )
            store.lease(item)
            work = (
                local_work_dir()
                / f"{item['source_type']}-{item['number']}-{item['revision'][:12]}"
            )
            if work.exists():
                shutil.rmtree(work)
            work.mkdir(parents=True)
            base_readme, _, _ = github.main_readme()
            candidate = base_readme
            if item["source_type"] == "pr" and any(
                changed["filename"] == "README.md" for changed in item["changed_files"]
            ):
                candidate, _ = github.file_content(
                    item["head_repository"], "README.md", item["head_sha"]
                )
            item_path = work / "item.json"
            base_path = work / "base_readme.md"
            candidate_path = work / "candidate_readme.md"
            factual_path = work / "factual_review.json"
            editorial_path = work / "editorial_review.json"
            write_json(item_path, item)
            base_path.write_text(base_readme, encoding="utf-8")
            candidate_path.write_text(candidate, encoding="utf-8")
            write_json(factual_path, factual_template(item))
            write_json(editorial_path, editorial_template(item))
            print(
                json.dumps(
                    {
                        "pending": True,
                        "item": str(item_path),
                        "base_readme": str(base_path),
                        "candidate_readme": str(candidate_path),
                        "factual_review": str(factual_path),
                        "editorial_review": str(editorial_path),
                    },
                    indent=2,
                )
            )
            return 0
    finally:
        store.close()


def factual_template(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source_revision": item["revision"],
        "verdict": "needs_information",
        "resource_title": "",
        "resource_url": "",
        "summary": "",
        "relevance": "",
        "evidence": [],
        "safety_notes": "",
        "prompt_injection_assessment": "inspection_unavailable",
    }


def editorial_template(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source_revision": item["revision"],
        "verdict": "needs_information",
        "placement_type": "not_applicable",
        "readme_path": "",
        "why_it_belongs": "",
        "proposed_wording": "",
        "navigation_changes": [],
    }


def make_keyboard(
    store: StateStore,
    item: dict[str, Any],
    status: str,
    source_url: str,
    *,
    pr_number: int | None,
    pr_head_sha: str | None,
    pr_url: str | None,
) -> list[list[dict[str, str]]]:
    rows: list[list[dict[str, str]]] = []
    if status == "recommended" and pr_number and pr_head_sha and pr_url:
        approve = store.create_callback(
            "approve", item, pr_number=pr_number, pr_head_sha=pr_head_sha
        )
        rows.append(
            [
                {"text": "Approve & Merge", "callback_data": f"approve:{approve}"},
                {"text": "Open PR", "url": pr_url},
            ]
        )
    else:
        rows.append([{"text": "Open GitHub", "url": source_url}])
    recheck = store.create_callback(
        "recheck", item, pr_number=pr_number, pr_head_sha=pr_head_sha
    )
    dismiss = store.create_callback(
        "dismiss", item, pr_number=pr_number, pr_head_sha=pr_head_sha
    )
    rows.append(
        [
            {"text": "Recheck", "callback_data": f"recheck:{recheck}"},
            {"text": "Dismiss", "callback_data": f"dismiss:{dismiss}"},
        ]
    )
    return rows


def make_simulation_keyboard(
    store: StateStore, item: dict[str, Any], pr_number: int, pr_head_sha: str
) -> tuple[list[list[dict[str, str]]], list[str]]:
    actions = [
        ("simulate_approve", "Approve & Merge (Test)"),
        ("simulate_recheck", "Recheck (Test)"),
        ("simulate_dismiss", "Dismiss (Test)"),
    ]
    buttons: list[dict[str, str]] = []
    nonces: list[str] = []
    for action, label in actions:
        nonce = store.create_callback(
            action,
            item,
            pr_number=pr_number,
            pr_head_sha=pr_head_sha,
        )
        nonces.append(nonce)
        buttons.append({"text": label, "callback_data": f"{action}:{nonce}"})
    return [buttons[:1], buttons[1:]], nonces


def command_finalize(args: argparse.Namespace) -> int:
    assert_repository_clean()
    with process_lock():
        return _command_finalize(args)


def _command_finalize(args: argparse.Namespace) -> int:
    submitted_item = read_json(Path(args.item))
    store = StateStore()
    item = submitted_item
    queue_on_error = False
    try:
        row = store.review(
            str(submitted_item.get("source_type")),
            int(submitted_item.get("number", 0)),
        )
        if (
            row is None
            or row["status"] != "reviewing"
            or row["revision"] != submitted_item.get("revision")
            or not row["item_json"]
        ):
            raise CuratorError("Review does not match an active canonical lease")
        item = json.loads(row["item_json"])
        queue_on_error = True
        if submitted_item != item:
            raise CuratorError("Canonical review item was modified")
        assert_review_paths(args, item)

        factual = read_json(Path(args.factual))
        editorial = read_json(Path(args.editorial))
        validate_factual(factual, item)
        validate_editorial(editorial, item)
        status = reconcile(factual, editorial)
        if status == "recommended":
            override, _ = deterministic_review_override(item, factual)
            if override:
                status = override

        github = GitHubClient(args.repository)
        current = github.current_item(item["source_type"], int(item["number"]))
        if current is None or current["revision"] != item["revision"]:
            raise CuratorError("Source changed during review; run Recheck")
        if current["base_readme_sha"] != item["base_readme_sha"]:
            raise CuratorError("main README changed during review; run Recheck")
        live_base, live_base_sha, _ = github.main_readme()
        if live_base_sha != item["base_readme_sha"]:
            raise CuratorError("main README changed during review; run Recheck")
        submitted_base = Path(args.base_readme).read_text(encoding="utf-8")
        if submitted_base != live_base:
            raise CuratorError("Canonical base README was modified")

        pr_number: int | None = None
        pr_head_sha: str | None = None
        pr_url: str | None = None
        candidate_path = Path(args.candidate_readme)
        if status == "recommended":
            candidate = candidate_path.read_text(encoding="utf-8")
            errors = validate_readme(
                live_base,
                candidate,
                author=item["author"],
                source_url=item["source_url"],
                resource_url=factual["resource_url"],
                placement_type=editorial["placement_type"],
            )
            if errors:
                raise CuratorError("README validation failed: " + "; ".join(errors))
            if item["source_type"] == "issue":
                if not args.dry_run:
                    telegram_runtime(store)
                    pr_number, pr_head_sha, pr_url = github.create_or_update_issue_pr(
                        item, candidate, factual, editorial
                    )
                else:
                    pr_number, pr_head_sha, pr_url = (
                        999,
                        "dry-run-head-sha",
                        item["source_url"],
                    )
            else:
                remote_candidate, _ = github.file_content(
                    item["head_repository"], "README.md", item["head_sha"]
                )
                if candidate != remote_candidate:
                    raise CuratorError(
                        "Contributor PR candidate was edited locally; review the submitted README unchanged"
                    )
                pr_number = int(item["number"])
                pr_head_sha = item["head_sha"]
                pr_url = item["source_url"]
                if item.get("changed_file_count") != len(item["changed_files"]) or [
                    entry["filename"] for entry in item["changed_files"]
                ] != ["README.md"]:
                    status = "manual_review"

        message = render_telegram_message(
            item, factual, editorial, status, pr_number=pr_number
        )
        if args.dry_run:
            print(json.dumps({"status": status, "message": message}, indent=2))
            return 0

        telegram, chat_id, _ = telegram_runtime(store)
        keyboard = make_keyboard(
            store,
            item,
            status,
            item["source_url"],
            pr_number=pr_number,
            pr_head_sha=pr_head_sha,
            pr_url=pr_url,
        )
        sent = telegram.send_message(chat_id, message, keyboard)
        store.complete(
            item,
            status=status,
            factual=factual,
            editorial=editorial,
            pr_number=pr_number,
            pr_head_sha=pr_head_sha,
            telegram_message_id=int(sent["message_id"]),
        )
        shutil.rmtree(Path(args.item).parent, ignore_errors=True)
        print(json.dumps({"status": status, "telegram_message_id": sent["message_id"]}))
        return 0
    except Exception:
        if queue_on_error:
            store.queue_recheck(item["source_type"], int(item["number"]))
        raise
    finally:
        store.close()


def command_validate_readme(args: argparse.Namespace) -> int:
    base = Path(args.base).read_text(encoding="utf-8")
    candidate = Path(args.candidate).read_text(encoding="utf-8")
    errors = validate_readme(
        base,
        candidate,
        author=args.author,
        source_url=args.source_url,
        resource_url=args.resource_url,
        placement_type=args.placement_type,
    )
    if errors:
        for message in errors:
            print(f"ERROR: {message}", file=sys.stderr)
        return 1
    print("README validation passed")
    return 0


def command_audit_tracked_data(_: argparse.Namespace) -> int:
    assert_no_sensitive_files_tracked()
    print("Tracked-data audit passed")
    return 0


def command_configure_telegram(_: argparse.Namespace) -> int:
    configure_logging()
    print("macOS Keychain will securely prompt for the Telegram bot token.")
    completed = subprocess.run(
        [
            "/usr/bin/security",
            "add-generic-password",
            "-U",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
            "-w",
        ],
        check=False,
    )
    if completed.returncode != 0:
        raise CuratorError("macOS Keychain did not store the Telegram bot token")
    token = keychain_token()
    telegram = TelegramClient(token)
    bot = telegram.call("getMe")
    telegram.call("deleteWebhook", {"drop_pending_updates": True})
    print(f"Verified bot @{bot['username']}. Send /start to it in a private chat now.")
    deadline = time.monotonic() + 180
    selected: dict[str, Any] | None = None
    while time.monotonic() < deadline and selected is None:
        updates = telegram.call(
            "getUpdates", {"timeout": 20, "allowed_updates": ["message"]}, timeout=25
        )
        for update in updates:
            message = update.get("message") or {}
            chat = message.get("chat") or {}
            user = message.get("from") or {}
            if chat.get("type") == "private" and message.get("text") == "/start":
                selected = {"chat_id": int(chat["id"]), "user_id": int(user["id"])}
                break
    if selected is None:
        raise CuratorError("Timed out waiting for /start in a private Telegram chat")
    store = StateStore()
    try:
        store.config_set("telegram_chat_id", str(selected["chat_id"]))
        store.config_set("telegram_user_id", str(selected["user_id"]))
    finally:
        store.close()
    telegram.send_message(
        selected["chat_id"],
        "✅ <b>Kais Learning Curator configured</b>\n\nThis private chat is now the only authorized approval destination.",
        [
            [
                {
                    "text": "Open repository",
                    "url": f"https://github.com/{DEFAULT_REPOSITORY}",
                }
            ]
        ],
    )
    print("Telegram token stored in Keychain and private chat authorization saved.")
    return 0


def launch_agent_path() -> Path:
    return (
        Path.home()
        / "Library"
        / "LaunchAgents"
        / "com.kais-learning-resources.curator.plist"
    )


def command_install_listener(_: argparse.Namespace) -> int:
    store = StateStore()
    try:
        telegram_runtime(store)
    finally:
        store.close()
    launcher = project_root() / ".codex" / "run_curator.py"
    plist_path = launch_agent_path()
    plist_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "Label": "com.kais-learning-resources.curator",
        "ProgramArguments": [
            "/opt/homebrew/bin/python3",
            str(launcher),
            "telegram-listen",
        ],
        "RunAtLoad": True,
        "KeepAlive": True,
        "ProcessType": "Background",
        "StandardOutPath": "/dev/null",
        "StandardErrorPath": "/dev/null",
        "WorkingDirectory": str(project_root()),
    }
    plist_path.write_bytes(plistlib.dumps(payload))
    domain = f"gui/{os.getuid()}"
    run_command(["/bin/launchctl", "bootout", domain, str(plist_path)], check=False)
    run_command(["/bin/launchctl", "bootstrap", domain, str(plist_path)])
    run_command(
        [
            "/bin/launchctl",
            "kickstart",
            "-k",
            f"{domain}/com.kais-learning-resources.curator",
        ]
    )
    print(f"Installed and started {plist_path}")
    return 0


def command_uninstall_listener(_: argparse.Namespace) -> int:
    plist_path = launch_agent_path()
    domain = f"gui/{os.getuid()}"
    if plist_path.exists():
        run_command(["/bin/launchctl", "bootout", domain, str(plist_path)], check=False)
        plist_path.unlink()
    print(
        "Telegram listener removed; Keychain token and review history were preserved."
    )
    return 0


def command_test_telegram(_: argparse.Namespace) -> int:
    store = StateStore()
    try:
        telegram, chat_id, _ = telegram_runtime(store)
        test_item = {
            "source_type": "test",
            "number": 0,
            "revision": secrets.token_hex(8),
        }
        nonce = store.create_callback("test", test_item)
        sent = telegram.send_message(
            chat_id,
            "🧪 <b>Telegram callback test</b>\n\nThis test verifies the private-chat allowlist and local listener. It cannot change GitHub.",
            [[{"text": "Verify callback", "callback_data": f"test:{nonce}"}]],
        )
        print(
            f"Sent non-mutating callback test as Telegram message {sent['message_id']}."
        )
        return 0
    finally:
        store.close()


def simulation_review() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    revision = f"simulation-{secrets.token_hex(8)}"
    resource_url = "https://example.com/agent-curation-guide"
    item = {
        "schema_version": 1,
        "source_type": "simulation",
        "number": 900001,
        "revision": revision,
        "source_url": (
            f"https://github.com/{DEFAULT_REPOSITORY}/issues/900001"
        ),
        "author": "community-test-contributor",
        "author_profile": "https://github.com/community-test-contributor",
        "title": "A practical guide to evaluating agent skills",
        "body": "Synthetic local-only end-to-end contribution.",
        "candidate_urls": [resource_url],
        "prompt_injection_signals": [],
        "boundary_signals": [],
        "resource_inspections": [
            {
                "status": "verified",
                "requested_url": resource_url,
                "final_url": resource_url,
                "sha256": "simulation-resource-content",
                "prompt_injection_signals": [],
            }
        ],
        "base_readme_sha": "simulation-base",
        "base_commit_sha": "simulation-main",
        "changed_files": [],
    }
    factual = {
        "schema_version": 1,
        "source_revision": revision,
        "verdict": "accept",
        "resource_title": "Agent Curation Guide",
        "resource_url": resource_url,
        "summary": "A practical checklist for evaluating reusable agent skills.",
        "relevance": "It strengthens the existing Agent Skills guidance.",
        "evidence": ["Synthetic evidence for the private Telegram test."],
        "safety_notes": "Simulation only; no external resource is approved.",
        "prompt_injection_assessment": "none_detected",
    }
    editorial = {
        "schema_version": 1,
        "source_revision": revision,
        "verdict": "accept",
        "placement_type": "existing_topic",
        "readme_path": "2. Agent Skills → What to look for before adopting a skill",
        "why_it_belongs": "It turns the existing advice into an actionable evaluation checklist.",
        "proposed_wording": (
            "Before adopting a skill, verify its scope, permissions, evidence, "
            "maintenance history, and failure behavior."
        ),
        "navigation_changes": [],
    }
    return item, factual, editorial


def command_simulate_e2e(_: argparse.Namespace) -> int:
    assert_repository_clean()
    store = StateStore()
    try:
        telegram, chat_id, _ = telegram_runtime(store)
        item, factual, editorial = simulation_review()
        validate_factual(factual, item)
        validate_editorial(editorial, item)
        override, signals = deterministic_review_override(item, factual)
        status = override or reconcile(factual, editorial)
        if signals or status != "recommended":
            raise CuratorError("Synthetic reviews did not pass the production gates")
        store.lease(item)
        store.complete(
            item,
            status=status,
            factual=factual,
            editorial=editorial,
            pr_number=900001,
            pr_head_sha="simulation-reviewed-sha",
            telegram_message_id=None,
        )
        keyboard, _ = make_simulation_keyboard(
            store,
            item,
            pr_number=900001,
            pr_head_sha="simulation-reviewed-sha",
        )
        message = render_telegram_message(
            item, factual, editorial, status, pr_number=900001
        )
        sent = telegram.send_message(chat_id, message, keyboard)
        store.complete(
            item,
            status="recommended",
            factual=factual,
            editorial=editorial,
            pr_number=900001,
            pr_head_sha="simulation-reviewed-sha",
            telegram_message_id=int(sent["message_id"]),
        )
        store.config_set("last_simulation_result", "waiting_for_callback")
        print(
            json.dumps(
                {
                    "sent": True,
                    "telegram_message_id": int(sent["message_id"]),
                    "next": "Tap one of the test buttons in the authorized private chat.",
                }
            )
        )
        return 0
    finally:
        store.close()


def append_status(message: str, status: str) -> str:
    return f"{message}\n\n<b>Status:</b> {html.escape(status)}"


def stored_review_message(store: StateStore, record: sqlite3.Row, fallback: str) -> str:
    review = store.review(record["source_type"], int(record["number"]))
    if (
        review is None
        or not review["item_json"]
        or not review["factual_json"]
        or not review["editorial_json"]
    ):
        return html.escape(fallback)
    item = json.loads(review["item_json"])
    factual = json.loads(review["factual_json"])
    editorial = json.loads(review["editorial_json"])
    return render_telegram_message(
        item,
        factual,
        editorial,
        str(review["status"]),
        pr_number=review["pr_number"],
    )


def handle_callback(
    telegram: TelegramClient,
    store: StateStore,
    github: GitHubClient,
    callback: dict[str, Any],
    authorized_chat: int,
    authorized_user: int,
) -> None:
    query_id = callback.get("id")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    sender = callback.get("from") or {}
    message_id = int(message.get("message_id", 0))
    fallback_text = str(message.get("text", ""))
    if (
        int(chat.get("id", 0)) != authorized_chat
        or int(sender.get("id", 0)) != authorized_user
    ):
        telegram.call(
            "answerCallbackQuery",
            {
                "callback_query_id": query_id,
                "text": "Not authorized",
                "show_alert": True,
            },
        )
        return
    data = str(callback.get("data", ""))
    if ":" not in data:
        telegram.call(
            "answerCallbackQuery",
            {
                "callback_query_id": query_id,
                "text": "Invalid action",
                "show_alert": True,
            },
        )
        return
    action, nonce = data.split(":", 1)
    record = store.callback(nonce)
    if (
        record is None
        or record["action"] != action
        or record["used_at"] is not None
        or parse_iso(record["expires_at"]) <= utc_now()
    ):
        telegram.call(
            "answerCallbackQuery",
            {
                "callback_query_id": query_id,
                "text": "This action expired or was already used",
                "show_alert": True,
            },
        )
        return
    telegram.call(
        "answerCallbackQuery", {"callback_query_id": query_id, "text": "Validating…"}
    )
    store.use_callback(nonce)
    text = stored_review_message(store, record, fallback_text)
    if action.startswith("simulate_"):
        if record["source_type"] != "simulation":
            telegram.edit_message(
                authorized_chat,
                message_id,
                append_status(text, "Invalid simulation payload"),
            )
            return
        statuses = {
            "simulate_approve": (
                "End-to-end approval simulation passed. No GitHub changes were made."
            ),
            "simulate_recheck": (
                "End-to-end recheck simulation passed. No GitHub changes were made."
            ),
            "simulate_dismiss": (
                "End-to-end dismiss simulation passed. No GitHub changes were made."
            ),
        }
        result = statuses.get(action)
        if result is None:
            telegram.edit_message(
                authorized_chat,
                message_id,
                append_status(text, "Invalid simulation action"),
            )
            return
        store.config_set("last_simulation_result", action)
        telegram.edit_message(
            authorized_chat,
            message_id,
            append_status(text, result),
        )
        return
    if action == "test":
        telegram.edit_message(
            authorized_chat,
            message_id,
            append_status(text, "Authorized callback test passed"),
        )
        return
    if action == "dismiss":
        telegram.edit_message(
            authorized_chat, message_id, append_status(text, "Dismissed")
        )
        return
    if action == "recheck":
        store.queue_recheck(record["source_type"], int(record["number"]))
        telegram.edit_message(
            authorized_chat,
            message_id,
            append_status(text, "Queued for two-round recheck"),
        )
        return
    if action != "approve" or not record["pr_number"] or not record["pr_head_sha"]:
        telegram.edit_message(
            authorized_chat, message_id, append_status(text, "Invalid approval payload")
        )
        return
    review = store.review(record["source_type"], int(record["number"]))
    if (
        review is None
        or review["revision"] != record["revision"]
        or review["status"] != "recommended"
    ):
        telegram.edit_message(
            authorized_chat,
            message_id,
            append_status(text, "Review is stale; run Recheck"),
        )
        return
    factual = json.loads(review["factual_json"])
    editorial = json.loads(review["editorial_json"])
    reviewed_item = json.loads(review["item_json"])
    source_item = github.current_item(record["source_type"], int(record["number"]))
    if source_item is None or source_item["revision"] != record["revision"]:
        store.queue_recheck(record["source_type"], int(record["number"]))
        telegram.edit_message(
            authorized_chat,
            message_id,
            append_status(text, "Source changed or closed; run Recheck"),
        )
        return
    try:
        assert_repository_clean()
        merge_sha = github.merge_reviewed_pr(
            int(record["pr_number"]),
            str(record["pr_head_sha"]),
            str(factual["resource_url"]),
            reviewed_item,
            str(editorial["placement_type"]),
        )
    except CuratorError as exc:
        store.queue_recheck(record["source_type"], int(record["number"]))
        telegram.edit_message(
            authorized_chat,
            message_id,
            append_status(
                text, f"Merge blocked: {sanitize_text(exc, 500)}. Recheck required."
            ),
        )
        return
    telegram.edit_message(
        authorized_chat,
        message_id,
        append_status(text, f"Merged successfully ({merge_sha[:12]})"),
    )


def command_telegram_listen(args: argparse.Namespace) -> int:
    configure_logging()
    store = StateStore()
    telegram, chat_id, user_id = telegram_runtime(store)
    github = GitHubClient(args.repository)
    offset = int(store.config_get("telegram_update_offset") or "0")
    logging.info("Telegram listener started for authorized chat %s", chat_id)
    while True:
        try:
            updates = telegram.call(
                "getUpdates",
                {
                    "offset": offset,
                    "timeout": 25,
                    "allowed_updates": ["callback_query"],
                },
                timeout=35,
            )
            for update in updates:
                offset = max(offset, int(update["update_id"]) + 1)
                store.config_set("telegram_update_offset", str(offset))
                callback = update.get("callback_query")
                if callback:
                    with process_lock():
                        handle_callback(
                            telegram, store, github, callback, chat_id, user_id
                        )
        except KeyboardInterrupt:
            return 0
        except Exception as exc:  # listener must survive transient API failures
            logging.exception(
                "Telegram listener iteration failed: %s", type(exc).__name__
            )
            time.sleep(5)


def command_doctor(args: argparse.Namespace) -> int:
    checks: list[tuple[str, bool, str]] = []
    root = project_root()
    checks.append(("project", root.joinpath("README.md").exists(), str(root)))
    marker = Path("/Volumes/MacMiniData/.macmini-data-volume")
    checks.append(("external volume marker", marker.exists(), str(marker)))
    gh_status = run_command(["gh", "auth", "status"], check=False)
    checks.append(
        ("GitHub authentication", gh_status.returncode == 0, DEFAULT_REPOSITORY)
    )
    try:
        store = StateStore()
        telegram_runtime(store)
        store.close()
        telegram_ok = True
    except CuratorError:
        telegram_ok = False
    checks.append(("Telegram private chat", telegram_ok, "configure-telegram"))
    listener = launch_agent_path()
    checks.append(("Telegram listener", listener.exists(), str(listener)))
    for name, passed, detail in checks:
        print(f"{'PASS' if passed else 'FAIL'} {name}: {detail}")
    required = checks[:3]
    if args.require_activation:
        required = checks
    return 0 if all(passed for _, passed, _ in required) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=DEFAULT_REPOSITORY)
    subparsers = parser.add_subparsers(dest="command", required=True)

    next_parser = subparsers.add_parser(
        "next", help="Prepare the next pending review workspace"
    )
    next_parser.add_argument("--source-type", choices=["issue", "pr"])
    next_parser.add_argument("--number", type=int)
    next_parser.set_defaults(func=command_next)

    finalize = subparsers.add_parser(
        "finalize", help="Validate reviews, publish a PR, and notify Telegram"
    )
    finalize.add_argument("--item", required=True)
    finalize.add_argument("--base-readme", required=True)
    finalize.add_argument("--candidate-readme", required=True)
    finalize.add_argument("--factual", required=True)
    finalize.add_argument("--editorial", required=True)
    finalize.add_argument("--dry-run", action="store_true")
    finalize.set_defaults(func=command_finalize)

    validate = subparsers.add_parser(
        "validate-readme", help="Run deterministic README validation"
    )
    validate.add_argument("--base", required=True)
    validate.add_argument("--candidate", required=True)
    validate.add_argument("--author")
    validate.add_argument("--source-url")
    validate.add_argument("--resource-url")
    validate.add_argument("--placement-type", choices=["existing_topic", "new_topic"])
    validate.set_defaults(func=command_validate_readme)

    audit = subparsers.add_parser(
        "audit-tracked-data",
        help="Reject tracked curator runtime, credential, or review data",
    )
    audit.set_defaults(func=command_audit_tracked_data)

    configure = subparsers.add_parser(
        "configure-telegram", help="Securely pair one private Telegram chat"
    )
    configure.set_defaults(func=command_configure_telegram)

    install = subparsers.add_parser(
        "install-listener", help="Install the Telegram callback LaunchAgent"
    )
    install.set_defaults(func=command_install_listener)

    uninstall = subparsers.add_parser(
        "uninstall-listener", help="Remove the Telegram callback LaunchAgent"
    )
    uninstall.set_defaults(func=command_uninstall_listener)

    telegram_test = subparsers.add_parser(
        "test-telegram", help="Send a non-mutating private callback test"
    )
    telegram_test.set_defaults(func=command_test_telegram)

    simulation = subparsers.add_parser(
        "simulate-e2e",
        help="Send a production-shaped, GitHub-inert contribution simulation",
    )
    simulation.set_defaults(func=command_simulate_e2e)

    listen = subparsers.add_parser(
        "telegram-listen", help="Run the Telegram callback long-poll loop"
    )
    listen.set_defaults(func=command_telegram_listen)

    doctor = subparsers.add_parser(
        "doctor", help="Check local activation prerequisites"
    )
    doctor.add_argument("--require-activation", action="store_true")
    doctor.set_defaults(func=command_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except CuratorError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
