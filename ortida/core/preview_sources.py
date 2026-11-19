"""Bounded public-source checks for the owner-authorized local preview."""

import hashlib
import http.client
import ipaddress
import re
import socket
import ssl
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit


class SourceCheckError(ValueError):
    pass


@dataclass
class PublicPost:
    key: str
    text: str = ""
    published_on: date | None = None
    links: list[str] = field(default_factory=list)
    forwarded: bool = False

    @property
    def url(self):
        return f"https://t.me/s/{self.key}"

    @property
    def fingerprint(self):
        value = f"{self.key}\n{self.published_on}\n{self.text}\n{sorted(set(self.links))}\n{self.forwarded}"
        return hashlib.sha256(value.encode()).hexdigest()


class TelegramParser(HTMLParser):
    """Read message text, embedded link previews, and attribution (excluding views and channel bios)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.posts = []
        self.depth = 0
        self.post_depth = 0
        self.text_depth = 0
        self.preview_depth = 0
        self.current = None
        self.in_reply = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if "tgme_widget_message_reply" in classes:
            self.in_reply = True
        if tag == "div":
            self.depth += 1
            key = attrs.get("data-post", "")
            if "tgme_widget_message" in classes and re.fullmatch(r"[A-Za-z0-9_]+/[0-9]+", key):
                self.current = PublicPost(key=key.lower())
                self.post_depth = self.depth
            if self.current and not self.in_reply and "tgme_widget_message_text" in classes:
                self.text_depth = self.depth
            if self.current and not self.in_reply and (
                "tgme_widget_message_link_preview" in classes
                or "link_preview_title" in classes
                or "link_preview_description" in classes
            ):
                if not self.preview_depth:
                    self.preview_depth = self.depth
                    if self.current.text:
                        self.current.text += "\n"
        if not self.current or self.in_reply:
            return
        if "tgme_widget_message_forwarded_from" in classes:
            self.current.forwarded = True
        if tag == "time" and "datetime" in attrs:
            try:
                self.current.published_on = date.fromisoformat(attrs["datetime"][:10])
            except ValueError:
                pass
        if tag == "a" and "tgme_widget_message_link_preview" in classes:
            if attrs.get("href", "").startswith("https://"):
                self.current.links.append(attrs["href"])
        if self.text_depth or self.preview_depth:
            if tag == "br":
                self.current.text += "\n"
            if tag == "a" and attrs.get("href", "").startswith("https://"):
                self.current.links.append(attrs["href"])

    def handle_data(self, data):
        if self.current and (self.text_depth or self.preview_depth) and not self.in_reply:
            self.current.text += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.in_reply = False
        if tag != "div":
            return
        if self.text_depth == self.depth:
            self.text_depth = 0
        if self.preview_depth == self.depth:
            self.preview_depth = 0
            if self.current:
                self.current.text += "\n"
        if self.current and self.post_depth == self.depth:
            self.current.text = re.sub(r"[ \t]+", " ", self.current.text).strip()
            self.posts.append(self.current)
            self.current = None
        self.depth -= 1


def telegram_posts(content, channel):
    parser = TelegramParser()
    parser.feed(content)
    return {post.key: post for post in parser.posts if post.key.split("/")[0] == channel.lower()}


ALLOWED_HOSTS = frozenset({
    "t.me", "abdukarimmirzayev.uz", "uznews.uz", "marketing.uz",
    "minio.tbcbank.uz",
    "www.youtube.com",
    "youtu.be",
    "daryo.uz",
    "www.daryo.uz",
    "repost.uz",
    "www.repost.uz",
    "kapital.uz",
    "www.kapital.uz",
    "umc.uz",
    "www.umc.uz",
    "web.englify.uz",
})
MAX_HTML_BYTES = 2_000_000
MAX_PDF_BYTES = 20_000_000


def public_fetch(url, *, allowed_hosts=ALLOWED_HOSTS):
    """Pin a public DNS answer, validate TLS for the hostname, and refuse redirects."""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname not in allowed_hosts
            or parsed.port not in {None, 443} or parsed.username or parsed.password
            or "\\" in url or any(char.isspace() for char in url)):
        raise SourceCheckError("unsupported_url")
    addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise SourceCheckError("nonpublic_address")
    address = addresses[0][4][0]
    connection = http.client.HTTPSConnection(parsed.hostname, timeout=15)
    raw_socket = socket.create_connection((address, 443), timeout=15)
    try:
        connection.sock = ssl.create_default_context().wrap_socket(raw_socket, server_hostname=parsed.hostname)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        connection.request("GET", path, headers={
            "User-Agent": "OrtidaPreview/0.1 (bounded public-source check)",
            "Accept": "text/html,application/pdf;q=0.9", "Accept-Encoding": "identity",
        })
        response = connection.getresponse()
        # A provider denial or redirect is recorded, never followed to a different host.
        if response.status != 200:
            return response.status, b"", response.getheader("Content-Type", "")
        content_type = response.getheader("Content-Type", "")
        limit = MAX_PDF_BYTES if "application/pdf" in content_type else MAX_HTML_BYTES
        if int(response.getheader("Content-Length", "0")) > limit:
            raise SourceCheckError("response_too_large")
        content = response.read(limit + 1)
        if len(content) > limit:
            raise SourceCheckError("response_too_large")
        return response.status, content, content_type
    finally:
        connection.close()
        raw_socket.close()
