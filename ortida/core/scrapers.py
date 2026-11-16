"""Multi-platform public social and publisher scrapers feeding SocialPostIngest."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote_plus, urlparse

from . import preview_sources, preview_triage
from .models import CreatorPreviewProfile, SocialPostIngest

SCRAPER_ALLOWED_HOSTS = preview_sources.ALLOWED_HOSTS | {
    "instagram.com",
    "www.instagram.com",
    "tiktok.com",
    "www.tiktok.com",
    "m.youtube.com",
    "spot.uz",
    "www.spot.uz",
    "kun.uz",
    "www.kun.uz",
    "gazeta.uz",
    "www.gazeta.uz",
    "pr.uz",
    "www.pr.uz",
    "taf25.marketing.uz",
    "taf26.marketing.uz",
}

MENTION_RE = re.compile(r"(?<![\w.])@([A-Za-z0-9_][A-Za-z0-9_.]{1,62})")
URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
STRIP_TAGS_RE = re.compile(r"<[^>]+>")
JSON_LD_RE = re.compile(
    r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)


@dataclass
class ScrapedPost:
    """Normalized public post record ready for SocialPostIngest storage."""

    platform: str
    author_handle: str
    source_url: str
    text: str
    source_date: dt.date | None = None
    mentioned_handles: list[str] = field(default_factory=list)
    external_links: list[str] = field(default_factory=list)
    media_urls: list[str] = field(default_factory=list)
    title: str = ""
    forwarded: bool = False


class _MetaAndTextParser(HTMLParser):
    """Extract meta tags, links, and readable paragraph text from HTML pages."""

    def __init__(self) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}
        self.links: list[str] = []
        self.text_chunks: list[str] = []
        self._in_ignored = False
        self._in_title = False
        self.title = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag in {"script", "style", "noscript"}:
            self._in_ignored = True
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").casefold()
            content = (attr_map.get("content") or "").strip()
            if key and content and key not in self.meta:
                self.meta[key] = content
        elif tag == "a":
            href = (attr_map.get("href") or "").strip()
            if href.startswith(("http://", "https://")) and href not in self.links:
                self.links.append(href)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._in_ignored = False
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if not cleaned:
            return
        if self._in_title and not self.title:
            self.title = cleaned
        if not self._in_ignored:
            self.text_chunks.append(cleaned)


def _extract_mentions_and_links(text: str, extra_links: list[str] | None = None) -> tuple[list[str], list[str]]:
    mentions: list[str] = []
    for match in MENTION_RE.findall(text):
        normalized = match.rstrip(".")
        if normalized and normalized not in mentions:
            mentions.append(normalized)
    links: list[str] = []
    for url in list(URL_RE.findall(text)) + list(extra_links or []):
        cleaned = url.rstrip(".,;:!?")
        if cleaned and cleaned not in links:
            links.append(cleaned)
    return mentions[:20], links[:20]


def _parse_iso_date(raw_value: str | int | float | None) -> dt.date | None:
    if raw_value is None or raw_value == "":
        return None
    if isinstance(raw_value, (int, float)) and raw_value > 1_000_000_000:
        return dt.datetime.fromtimestamp(float(raw_value), tz=dt.UTC).date()
    text = str(raw_value).strip()
    if len(text) >= 10:
        try:
            return dt.date.fromisoformat(text[:10])
        except ValueError:
            pass
    return None


def extract_telegram_earliest_post_id(html: str, channel: str) -> int | None:
    """Return the lowest numeric message ID found on a `t.me/s/<channel>` page for `?before=` pagination."""
    pattern = re.compile(rf"data-post=[\"']{re.escape(channel)}/(\d+)[\"']", re.IGNORECASE)
    ids = [int(match) for match in pattern.findall(html)]
    return min(ids) if ids else None


def parse_telegram_channel(
    html: str,
    channel_url: str,
    *,
    handle: str = "",
    limit: int = 50,
    since_year: int | None = None,
) -> list[ScrapedPost]:
    """Parse public Telegram `t.me/s/<channel>` HTML into ScrapedPost items."""
    posts: list[ScrapedPost] = []
    inferred_handle = handle or urlparse(channel_url).path.strip("/").split("/")[-1]
    parsed_map = preview_sources.telegram_posts(html, inferred_handle)

    for item in list(parsed_map.values())[:limit]:
        if item.forwarded:
            continue
        if since_year is not None and item.published_on and item.published_on.year < since_year:
            continue
        cleaned_text = preview_triage.clean_text(item.text)
        if not cleaned_text:
            continue
        raw_post_url = f"https://t.me/{item.key}"
        post_url = preview_triage.canonical_post_url(raw_post_url) or raw_post_url
        mentions, links = _extract_mentions_and_links(cleaned_text, item.links)
        posts.append(ScrapedPost(
            platform="telegram",
            author_handle=inferred_handle,
            source_url=post_url,
            source_date=item.published_on,
            text=cleaned_text[:10000],
            mentioned_handles=mentions,
            external_links=[u for u in links if "t.me/" not in u],
            title=cleaned_text[:120],
        ))
    return posts


def parse_instagram_source(
    payload_text: str,
    source_url: str,
    *,
    handle: str = "",
    limit: int = 30,
    since_year: int | None = None,
) -> list[ScrapedPost]:
    """Parse Instagram profile/post JSON, embedded JSON-LD, or HTML meta tags into ScrapedPost items."""
    posts: list[ScrapedPost] = []
    stripped = payload_text.lstrip()
    inferred_handle = handle or urlparse(source_url).path.strip("/").split("/")[0]

    if stripped.startswith("{"):
        try:
            data = json.loads(payload_text)
        except ValueError:
            data = {}

        # Support GraphQL timeline edges, v1 items, or flat posts arrays
        user_obj = (
            data.get("data", {}).get("user")
            or data.get("graphql", {}).get("user")
            or data.get("user")
            or {}
        )
        inferred_handle = user_obj.get("username") or data.get("username") or inferred_handle
        bio = str(user_obj.get("biography") or data.get("biography") or "").strip()
        external_bio_url = str(user_obj.get("external_url") or data.get("external_url") or "").strip()
        if bio:
            mentions, links = _extract_mentions_and_links(
                bio, [external_bio_url] if external_bio_url else None,
            )
            bio_url = preview_triage.canonical_post_url(source_url, allow_account=True) or source_url
            posts.append(ScrapedPost(
                platform="instagram",
                author_handle=inferred_handle,
                source_url=bio_url,
                text=f"Instagram bio: {bio}",
                mentioned_handles=mentions,
                external_links=links,
                title=f"@{inferred_handle} bio",
            ))

        edges = user_obj.get("edge_owner_to_timeline_media", {}).get("edges") or []
        items = data.get("items") or data.get("posts") or []
        for edge in edges[:limit]:
            node = edge.get("node") or {}
            pub_date = _parse_iso_date(node.get("taken_at_timestamp") or node.get("date"))
            if since_year is not None and pub_date and pub_date.year < since_year:
                continue
            caption_edges = node.get("edge_media_to_caption", {}).get("edges") or []
            caption = " ".join(
                str(c.get("node", {}).get("text") or "") for c in caption_edges
            ).strip()
            coauthors = [
                c.get("username") for c in (node.get("coauthor_producers") or []) if c.get("username")
            ]
            tagged_edges = node.get("edge_media_to_tagged_user", {}).get("edges") or []
            tagged_users = [
                t.get("node", {}).get("user", {}).get("username")
                for t in tagged_edges
                if t.get("node", {}).get("user", {}).get("username")
            ]
            if coauthors:
                caption = f"{caption} Coauthors: {', '.join('@' + u for u in coauthors)}".strip()
            if tagged_users:
                caption = f"{caption} Tagged: {', '.join('@' + u for u in tagged_users)}".strip()
            shortcode = node.get("shortcode") or ""
            is_video = bool(node.get("is_video"))
            kind_segment = "reel" if is_video else "p"
            post_url = f"https://www.instagram.com/{kind_segment}/{shortcode}/" if shortcode else source_url
            post_url = preview_triage.canonical_post_url(post_url, allow_account=True) or post_url
            if caption:
                mentions, links = _extract_mentions_and_links(caption)
                for c_handle in [*coauthors, *tagged_users]:
                    if c_handle and c_handle not in mentions:
                        mentions.append(c_handle)
                media_urls = [node["display_url"]] if node.get("display_url") else []
                posts.append(ScrapedPost(
                    platform="instagram",
                    author_handle=inferred_handle,
                    source_url=post_url,
                    source_date=pub_date,
                    text=caption[:10000],
                    mentioned_handles=mentions,
                    external_links=links,
                    media_urls=media_urls,
                    title=caption[:120],
                ))

        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            pub_date = _parse_iso_date(item.get("taken_at") or item.get("date"))
            if since_year is not None and pub_date and pub_date.year < since_year:
                continue
            raw_cap = item.get("caption")
            caption = (
                str(raw_cap.get("text") or "") if isinstance(raw_cap, dict) else str(raw_cap or "")
            ).strip()
            coauthors = [
                c.get("username") if isinstance(c, dict) else str(c).lstrip("@")
                for c in (item.get("coauthors") or item.get("coauthor_producers") or [])
                if c
            ]
            if coauthors:
                caption = f"{caption} Coauthors: {', '.join('@' + u for u in coauthors if u)}".strip()
            if not caption:
                continue
            code = item.get("code") or item.get("shortcode") or ""
            post_url = str(item.get("url") or (f"https://www.instagram.com/p/{code}/" if code else source_url))
            post_url = preview_triage.canonical_post_url(post_url, allow_account=True) or post_url
            mentions, links = _extract_mentions_and_links(caption)
            for c_handle in coauthors:
                if c_handle and c_handle not in mentions:
                    mentions.append(c_handle)
            posts.append(ScrapedPost(
                platform="instagram",
                author_handle=str(item.get("username") or inferred_handle),
                source_url=post_url,
                source_date=pub_date,
                text=caption[:10000],
                mentioned_handles=mentions,
                external_links=links,
                title=caption[:120],
            ))
        return posts

    # Check for embedded JSON-LD in HTML
    for match in JSON_LD_RE.findall(payload_text):
        try:
            ld = json.loads(match.strip())
        except ValueError:
            continue
        ld_items = ld if isinstance(ld, list) else [ld]
        for ld_obj in ld_items:
            if not isinstance(ld_obj, dict):
                continue
            caption = str(ld_obj.get("articleBody") or ld_obj.get("description") or ld_obj.get("caption") or "").strip()
            if not caption:
                continue
            pub_date = _parse_iso_date(ld_obj.get("uploadDate") or ld_obj.get("datePublished"))
            if since_year is not None and pub_date and pub_date.year < since_year:
                continue
            raw_url = str(ld_obj.get("url") or ld_obj.get("mainEntityOfPage") or source_url)
            canonical = preview_triage.canonical_post_url(raw_url, allow_account=True) or raw_url
            mentions, links = _extract_mentions_and_links(caption)
            posts.append(ScrapedPost(
                platform="instagram",
                author_handle=inferred_handle,
                source_url=canonical,
                source_date=pub_date,
                text=preview_triage.clean_text(caption)[:10000],
                mentioned_handles=mentions,
                external_links=links,
                title=str(ld_obj.get("headline") or caption[:120]),
            ))
    if posts:
        return posts[:limit]

    # HTML / embed fallback
    parser = _MetaAndTextParser()
    parser.feed(payload_text)
    description = (
        parser.meta.get("og:description")
        or parser.meta.get("description")
        or " ".join(parser.text_chunks[:8])
    ).strip()
    if description:
        canonical = preview_triage.canonical_post_url(source_url, allow_account=True) or source_url
        mentions, links = _extract_mentions_and_links(description, parser.links)
        posts.append(ScrapedPost(
            platform="instagram",
            author_handle=inferred_handle,
            source_url=canonical,
            source_date=_parse_iso_date(parser.meta.get("article:published_time")),
            text=preview_triage.clean_text(description)[:10000],
            mentioned_handles=mentions,
            external_links=links,
            title=parser.meta.get("og:title") or parser.title or description[:120],
        ))
    return posts


def parse_youtube_source(
    payload_text: str,
    source_url: str,
    *,
    handle: str = "",
    limit: int = 20,
    since_year: int | None = None,
) -> list[ScrapedPost]:
    """Parse YouTube Atom/RSS feeds or video HTML meta pages."""
    posts: list[ScrapedPost] = []
    stripped = payload_text.lstrip()
    if stripped.startswith("<") and ("<feed" in stripped[:300] or "<rss" in stripped[:300]):
        try:
            root = ET.fromstring(payload_text)
            ns = {
                "atom": "http://www.w3.org/2005/Atom",
                "media": "http://search.yahoo.com/mrss/",
            }
            entries = root.findall("atom:entry", ns) or root.findall(".//item")
            for entry in entries[:limit]:
                title = (
                    entry.findtext("atom:title", default="", namespaces=ns)
                    or entry.findtext("title", default="")
                ).strip()
                link_el = entry.find("atom:link", ns)
                entry_url = (
                    link_el.attrib.get("href")
                    if link_el is not None
                    else entry.findtext("link", default="")
                ) or source_url
                desc = (
                    entry.findtext("media:group/media:description", default="", namespaces=ns)
                    or entry.findtext("description", default="")
                ).strip()
                pub_date_raw = (
                    entry.findtext("atom:published", default="", namespaces=ns)
                    or entry.findtext("pubDate", default="")
                )
                pub_date = _parse_iso_date(pub_date_raw)
                if since_year is not None and pub_date and pub_date.year < since_year:
                    continue
                combined = f"{title}\n{desc}".strip()
                if combined:
                    canonical = preview_triage.canonical_post_url(entry_url, allow_account=True) or entry_url
                    mentions, links = _extract_mentions_and_links(combined)
                    posts.append(ScrapedPost(
                        platform="youtube",
                        author_handle=handle,
                        source_url=canonical,
                        source_date=pub_date,
                        text=combined[:10000],
                        mentioned_handles=mentions,
                        external_links=links,
                        title=title[:120],
                    ))
            return posts
        except ET.ParseError:
            pass

    parser = _MetaAndTextParser()
    parser.feed(payload_text)
    combined = " ".join(
        part
        for part in (
            parser.meta.get("og:title") or parser.title,
            parser.meta.get("og:description") or parser.meta.get("description") or "",
        )
        if part
    ).strip()
    if combined:
        canonical = preview_triage.canonical_post_url(source_url, allow_account=True) or source_url
        mentions, links = _extract_mentions_and_links(combined, parser.links)
        posts.append(ScrapedPost(
            platform="youtube",
            author_handle=handle,
            source_url=canonical,
            source_date=_parse_iso_date(parser.meta.get("datepublished") or parser.meta.get("uploaddate")),
            text=preview_triage.clean_text(combined)[:10000],
            mentioned_handles=mentions,
            external_links=links,
            title=combined[:120],
        ))
    return posts


def parse_tiktok_source(
    payload_text: str,
    source_url: str,
    *,
    handle: str = "",
    limit: int = 20,
    since_year: int | None = None,
) -> list[ScrapedPost]:
    """Parse TikTok profile JSON or HTML meta tags into ScrapedPost records."""
    posts: list[ScrapedPost] = []
    stripped = payload_text.lstrip()
    if stripped.startswith("{"):
        try:
            data = json.loads(payload_text)
        except ValueError:
            data = {}
        for item in (data.get("itemList") or data.get("items") or [])[:limit]:
            if not isinstance(item, dict):
                continue
            pub_date = _parse_iso_date(item.get("createTime"))
            if since_year is not None and pub_date and pub_date.year < since_year:
                continue
            desc = str(item.get("desc") or item.get("title") or "").strip()
            if not desc:
                continue
            author = item.get("author") if isinstance(item.get("author"), dict) else {}
            a_handle = str(author.get("uniqueId") or handle)
            video_id = str(item.get("id") or "")
            raw_url = str(
                item.get("url")
                or (f"https://www.tiktok.com/@{a_handle}/video/{video_id}" if video_id and a_handle else source_url)
            )
            canonical = preview_triage.canonical_post_url(raw_url, allow_account=True) or raw_url
            mentions, links = _extract_mentions_and_links(desc)
            posts.append(ScrapedPost(
                platform="tiktok",
                author_handle=a_handle,
                source_url=canonical,
                source_date=pub_date,
                text=desc[:10000],
                mentioned_handles=mentions,
                external_links=links,
                title=desc[:120],
            ))
        if posts:
            return posts

    parser = _MetaAndTextParser()
    parser.feed(payload_text)
    desc = (parser.meta.get("og:description") or parser.meta.get("description") or "").strip()
    if desc:
        canonical = preview_triage.canonical_post_url(source_url, allow_account=True) or source_url
        mentions, links = _extract_mentions_and_links(desc, parser.links)
        posts.append(ScrapedPost(
            platform="tiktok",
            author_handle=handle,
            source_url=canonical,
            text=preview_triage.clean_text(desc)[:10000],
            mentioned_handles=mentions,
            external_links=links,
            title=parser.meta.get("og:title") or desc[:120],
        ))
    return posts


def parse_web_article(
    payload_text: str,
    source_url: str,
    *,
    handle: str = "",
    limit: int = 20,
    since_year: int | None = None,
) -> list[ScrapedPost]:
    """Parse publisher RSS feeds or web articles for corporate, educator, and scandal reporting."""
    posts: list[ScrapedPost] = []
    stripped = payload_text.lstrip()
    if stripped.startswith("<") and ("<rss" in stripped[:300] or "<feed" in stripped[:300]):
        try:
            root = ET.fromstring(payload_text)
            for item in (root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry"))[:limit]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or source_url).strip()
                raw_desc = (item.findtext("description") or item.findtext("summary") or "").strip()
                clean_desc = preview_triage.clean_text(STRIP_TAGS_RE.sub(" ", raw_desc))
                pub_date = _parse_iso_date(item.findtext("pubDate") or item.findtext("published"))
                if since_year is not None and pub_date and pub_date.year < since_year:
                    continue
                combined = f"{title}. {clean_desc}".strip(". ")
                if combined:
                    mentions, links = _extract_mentions_and_links(combined)
                    posts.append(ScrapedPost(
                        platform="web",
                        author_handle=handle or urlparse(link).netloc,
                        source_url=link[:500],
                        source_date=pub_date,
                        text=combined[:10000],
                        mentioned_handles=mentions,
                        external_links=links,
                        title=title[:120],
                    ))
            if posts:
                return posts
        except ET.ParseError:
            pass

    parser = _MetaAndTextParser()
    parser.feed(payload_text)
    headline = parser.meta.get("og:title") or parser.title or ""
    body = parser.meta.get("og:description") or parser.meta.get("description") or ""
    extra_text = " ".join(chunk for chunk in parser.text_chunks[:30] if len(chunk) > 25)
    combined = preview_triage.clean_text(f"{headline}. {body} {extra_text}".strip())
    if combined:
        mentions, links = _extract_mentions_and_links(combined, parser.links)
        posts.append(ScrapedPost(
            platform="web",
            author_handle=handle or urlparse(source_url).netloc,
            source_url=source_url[:500],
            source_date=_parse_iso_date(parser.meta.get("article:published_time")),
            text=combined[:10000],
            mentioned_handles=mentions,
            external_links=links,
            title=headline[:120] or combined[:120],
        ))
    return posts


PARSERS: dict[str, Callable[..., list[ScrapedPost]]] = {
    "telegram": parse_telegram_channel,
    "instagram": parse_instagram_source,
    "youtube": parse_youtube_source,
    "tiktok": parse_tiktok_source,
    "web": parse_web_article,
}

_REJECTED_SOURCE_PATH_PREFIXES = frozenset({
    "instagram.com/iman.uz",
    "instagram.com/imanuz",
    "instagram.com/timuralimov",
    "youtube.com/@imaninvest",
    "t.me/msuratov",
    "t.me/s/msuratov",
    "t.me/littosmedia",
    "t.me/s/littosmedia",
    "t.me/nozimsafari",
    "t.me/s/nozimsafari",
    "t.me/imaninvest/118",
    "t.me/s/imaninvest/118",
    "t.me/imarat_development/1420",
    "t.me/s/imarat_development/1420",
    "t.me/abdukarimmirzayev/3110",
    "t.me/s/abdukarimmirzayev/3110",
    "t.me/xushnudbek/16420",
    "t.me/s/xushnudbek/16420",
    "t.me/kurbanoffnet/3210",
    "t.me/s/kurbanoffnet/3210",
    "t.me/kurbanoffnet/3345",
    "t.me/s/kurbanoffnet/3345",
    "t.me/trolluz/3180",
    "t.me/s/trolluz/3180",
    "t.me/trolluz/3945",
    "t.me/s/trolluz/3945",
    "t.me/trolluz/4120",
    "t.me/s/trolluz/4120",
    "tiktok.com/@bek_vines/video/7290001122",
    "tiktok.com/@timuralimov/video/7399112233",
})
_SYNTHETIC_IG_CODE_RE = re.compile(r"^[A-Z][A-Za-z0-9_]*[a-z][A-Z][a-z]+[0-9]{2}$")
_YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_IG_SHORTCODE_RE = re.compile(r"^/(?:[^/]+/)?(?:p|reel)/([^/?#]+)")


def is_verified_source_url(url: str) -> bool:
    """Return True if *url* is well-formed and free of known synthetic/broken source patterns."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False

    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host == "m.youtube.com":
        host = "youtube.com"
    path_norm = parsed.path.rstrip("/")
    canonical_key = f"{host}{path_norm}".lower()

    for rejected in _REJECTED_SOURCE_PATH_PREFIXES:
        if canonical_key == rejected or canonical_key.startswith(f"{rejected}/"):
            return False

    if host == "instagram.com":
        ig_match = _IG_SHORTCODE_RE.match(parsed.path)
        if ig_match:
            code_id = ig_match.group(1)
            if "-" in code_id or _SYNTHETIC_IG_CODE_RE.match(code_id):
                return False

    if host in {"youtube.com", "youtu.be"}:
        if host == "youtu.be":
            vid = path_norm.lstrip("/").split("/")[0]
            if vid and not _YOUTUBE_VIDEO_ID_RE.match(vid):
                return False
        else:
            qs = parse_qs(parsed.query)
            if "v" in qs and qs["v"]:
                if not _YOUTUBE_VIDEO_ID_RE.match(qs["v"][0]):
                    return False

    return True


def search_telegram_channel(
    channel: str,
    query: str,
    *,
    limit: int = 20,
    since_year: int | None = None,
    fetch_fn: Callable[..., tuple[int, bytes, str]] | None = None,
) -> list[ScrapedPost]:
    """Run server-side archive search against a public Telegram web preview channel (`t.me/s/<channel>?q=`)."""
    clean_channel = (channel or "").strip().lstrip("@").split("?")[0].rstrip("/").split("/")[-1]
    clean_query = (query or "").strip()
    if not clean_channel:
        return []
    channel_url = f"https://t.me/s/{clean_channel}"
    search_url = f"{channel_url}?q={quote_plus(clean_query)}" if clean_query else channel_url
    fetcher = fetch_fn or preview_sources.public_fetch
    status, body_bytes, _content_type = fetcher(search_url, allowed_hosts=SCRAPER_ALLOWED_HOSTS)
    if status != 200 or not body_bytes:
        return []
    html_text = body_bytes.decode("utf-8", errors="replace")
    return parse_telegram_channel(html_text, channel_url, handle=clean_channel, limit=limit, since_year=since_year)


def fetch_and_parse_source(
    url: str,
    *,
    platform: str,
    handle: str = "",
    fetch_fn: Callable[..., tuple[int, bytes, str]] | None = None,
    max_pages: int = 1,
    since_year: int | None = None,
) -> list[ScrapedPost]:
    """Fetch a public social/publisher source URL and parse posts safely, with multi-page archive support."""
    target_url = url
    if platform == "telegram" and target_url.startswith("https://t.me/") and not target_url.startswith("https://t.me/s/"):
        path = urlparse(target_url).path.strip("/")
        if path and "/" not in path:
            target_url = f"https://t.me/s/{path}"

    fetcher = fetch_fn or preview_sources.public_fetch
    parser_fn = PARSERS.get(platform, parse_web_article)

    all_posts: list[ScrapedPost] = []
    seen_urls: set[str] = set()
    current_url = target_url
    inferred_handle = handle or urlparse(target_url).path.strip("/").split("/")[-1]

    for _page in range(max(1, max_pages)):
        status, body_bytes, _content_type = fetcher(current_url, allowed_hosts=SCRAPER_ALLOWED_HOSTS)
        if status != 200 or not body_bytes:
            break
        text = body_bytes.decode("utf-8", errors="replace")
        batch = parser_fn(text, current_url, handle=handle, since_year=since_year)
        for post in batch:
            if post.source_url not in seen_urls:
                seen_urls.add(post.source_url)
                all_posts.append(post)
        if platform != "telegram" or max_pages <= 1:
            break
        earliest_id = extract_telegram_earliest_post_id(text, inferred_handle)
        if earliest_id is None or earliest_id <= 1:
            break
        if since_year is not None and batch and any(
            p.source_date is not None and p.source_date.year < since_year for p in batch
        ):
            break
        base_channel_url = target_url.split("?", 1)[0]
        next_url = f"{base_channel_url}?before={earliest_id}"
        if next_url == current_url:
            break
        current_url = next_url

    return all_posts


def ingest_scraped_posts(
    posts: list[ScrapedPost],
    *,
    creator: CreatorPreviewProfile | None = None,
) -> list[SocialPostIngest]:
    """Persist scraped posts into SocialPostIngest without duplicating existing URLs."""
    ingested: list[SocialPostIngest] = []
    for post in posts:
        if not post.source_url or not post.text:
            continue
        content_hash = hashlib.sha256(post.text.encode("utf-8")).hexdigest()
        defaults = {
            "platform": post.platform[:16],
            "creator": creator,
            "author_handle": post.author_handle[:80],
            "source_date": post.source_date,
            "raw_text": post.text[:12000],
            "media_urls": post.media_urls[:10],
            "mentioned_handles": post.mentioned_handles[:20],
            "external_links": post.external_links[:20],
            "content_hash": content_hash,
        }
        obj, created = SocialPostIngest.objects.get_or_create(
            source_url=post.source_url[:500],
            defaults=defaults,
        )
        if not created and creator is not None and obj.creator_id is None:
            obj.creator = creator
            obj.save(update_fields=["creator"])
        ingested.append(obj)
    return ingested
