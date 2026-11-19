import './tokens.css';
import './editorial.css';
import './map.css';
import { trackEvent } from './analytics';

document.documentElement.classList.add('has-js');

const CYRILLIC_MAP: Record<string, string> = {
  а: 'a', б: 'b', в: 'v', г: 'g', д: 'd', е: 'e', ё: 'yo', з: 'z', и: 'i', й: 'y',
  к: 'k', л: 'l', м: 'm', н: 'n', о: 'o', п: 'p', р: 'r', с: 's', т: 't', у: 'u',
  ф: 'f', х: 'x', ц: 'ts', э: 'e', ь: '', ы: 'i', ъ: '', ў: "o'", қ: 'q', ғ: "g'",
  ҳ: 'h', ж: 'j', ч: 'ch', ш: 'sh', щ: 'shch', ю: 'yu', я: 'ya',
};

function normalizeQuery(raw: string): string {
  const clean = raw
    .normalize('NFKC')
    .toLowerCase()
    .trim()
    .replace(/^@/, '')
    .replace(/[ʻ‘’ʼ`´]/g, "'");
  let out = '';
  for (const ch of clean) out += CYRILLIC_MAP[ch] ?? ch;
  return out.replace(/\s+/g, ' ').trim();
}

function looksLikeSocialUrl(value: string): boolean {
  const v = value.trim().toLowerCase();
  return (
    v.startsWith('https://') ||
    v.startsWith('http://') ||
    v.startsWith('t.me/') ||
    v.includes('instagram.com/') ||
    v.includes('youtube.com/') ||
    v.includes('youtu.be/')
  );
}

// Global '/' shortcut focuses the main lookup or search box
document.addEventListener('keydown', event => {
  if (
    event.key === '/' &&
    !event.altKey &&
    !event.ctrlKey &&
    !event.metaKey &&
    !document.activeElement?.matches('input, textarea, select, [contenteditable]')
  ) {
    const input =
      document.querySelector<HTMLInputElement>('[data-lookup-input]') ??
      document.querySelector<HTMLInputElement>('#map-search-input') ??
      document.querySelector<HTMLInputElement>('[data-global-search]');
    if (input) {
      event.preventDefault();
      input.focus();
    }
  }
});

// Homepage instant lookup + Paste-a-Link Checker inside the Obsidian Monolith
const lookupBox = document.querySelector<HTMLElement>('[data-lookup-box]');
if (lookupBox) {
  const input = lookupBox.querySelector<HTMLInputElement>('[data-lookup-input]');
  const list = lookupBox.querySelector<HTMLUListElement>('[data-lookup-results]');
  const linkBanner = lookupBox.querySelector<HTMLElement>('[data-link-checker]');
  const linkText = lookupBox.querySelector<HTMLElement>('[data-link-checker-text]');
  const linkAction = lookupBox.querySelector<HTMLAnchorElement>('[data-link-checker-action]');
  const items = list ? Array.from(list.querySelectorAll<HTMLLIElement>('li')) : [];
  const urlIndexRaw = document.getElementById('home-url-index')?.textContent;
  const urlIndex: Array<{ url_norm: string; title: string; href: string }> = urlIndexRaw ? JSON.parse(urlIndexRaw) : [];
  const submitBase = lookupBox.dataset.submitUrl || '/uz/submit';
  let activeIndex = -1;

  const checkLink = (rawValue: string): boolean => {
    if (!linkBanner || !linkText || !linkAction) return false;
    if (!looksLikeSocialUrl(rawValue)) {
      linkBanner.hidden = true;
      return false;
    }
    const cleanUrl = rawValue.trim().startsWith('http') ? rawValue.trim() : `https://${rawValue.trim()}`;
    const norm = cleanUrl.split('?', 1)[0].replace(/\/+$/, '').toLowerCase();
    const match = urlIndex.find(u => u.url_norm === norm);
    if (match) {
      linkText.textContent = `${linkBanner.dataset.foundLabel || 'Found:'} ${match.title}`;
      linkAction.href = match.href;
      linkAction.textContent = linkBanner.dataset.openLabel || 'Open →';
    } else {
      linkText.textContent = linkBanner.dataset.unloggedLabel || 'Not in archive yet';
      linkAction.href = `${submitBase}?url=${encodeURIComponent(cleanUrl)}`;
      linkAction.textContent = linkBanner.dataset.submitLabel || 'Submit →';
    }
    linkBanner.hidden = false;
    return true;
  };

  const refresh = () => {
    if (!input || !list) return;
    const isUrl = checkLink(input.value);
    if (isUrl) {
      list.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      return;
    }
    const term = normalizeQuery(input.value);
    let shown = 0;
    for (const item of items) {
      const match = Boolean(term && item.dataset.lookup?.includes(term) && shown < 8);
      item.hidden = !match;
      if (match) shown += 1;
    }
    list.hidden = shown === 0;
    input.setAttribute('aria-expanded', String(shown > 0));
    activeIndex = -1;
    items.forEach(li => li.querySelector('a')?.setAttribute('aria-selected', 'false'));
  };

  let logTimer: number | undefined;
  input?.addEventListener('input', () => {
    refresh();
    window.clearTimeout(logTimer);
    const term = input.value.trim();
    if (term.length >= 2) {
      logTimer = window.setTimeout(() => {
        trackEvent({ event_type: 'search_query', search_term: term });
      }, 650);
    }
  });
  input?.addEventListener('focus', refresh);
  lookupBox.addEventListener('focusout', event => {
    if (list && !lookupBox.contains(event.relatedTarget as Node)) {
      list.hidden = true;
      input?.setAttribute('aria-expanded', 'false');
    }
  });
  input?.addEventListener('keydown', event => {
    if (!list || list.hidden) return;
    if (event.key === 'Escape') {
      list.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      return;
    }
    const visible = items.filter(li => !li.hidden);
    if (!visible.length) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      activeIndex = (activeIndex + (event.key === 'ArrowDown' ? 1 : -1) + visible.length) % visible.length;
      items.forEach(li => li.querySelector('a')?.setAttribute('aria-selected', 'false'));
      visible[activeIndex]?.querySelector('a')?.setAttribute('aria-selected', 'true');
    } else if (event.key === 'Enter' && activeIndex >= 0) {
      event.preventDefault();
      visible[activeIndex]?.querySelector<HTMLAnchorElement>('a')?.click();
    }
  });
}

// Homepage Design C Animated Visual Story Canvases (Starburst + Own Business Comparison)
function mountHomeSignalCanvases() {
  const raw = document.getElementById('home-signal-data')?.textContent;
  if (!raw) return;
  const payload = JSON.parse(raw) as {
    burst?: { brand: string; creators: string[] } | null;
    own_pairs?: Array<{ a: string; b: string; own: boolean }>;
  };
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);

  // Card 1: Animated Starburst Wave Canvas
  const burstCanvas = document.querySelector<HTMLCanvasElement>('[data-home-burst]');
  if (burstCanvas && payload.burst) {
    const ctx = burstCanvas.getContext('2d');
    const creators = payload.burst.creators;
    if (ctx && creators.length) {
      let W = 0;
      let H = 0;
      const resize = () => {
        const r = burstCanvas.parentElement!.getBoundingClientRect();
        W = Math.max(120, r.width);
        H = Math.max(120, r.height);
        burstCanvas.width = Math.round(W * dpr);
        burstCanvas.height = Math.round(H * dpr);
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      };
      resize();
      new ResizeObserver(resize).observe(burstCanvas.parentElement!);

      let t = 0;
      const loop = () => {
        t += reducedMotion ? 0 : 0.02;
        ctx.clearRect(0, 0, W, H);
        const cx = W / 2;
        const cy = H / 2;
        const count = Math.min(8, Math.max(3, creators.length));
        const baseDist = Math.min(W, H) * 0.31;

        for (let i = 0; i < count; i++) {
          const ang = (i / count) * Math.PI * 2 - 0.35 + (reducedMotion ? 0 : Math.sin(t * 0.5 + i) * 0.05);
          const dist = baseDist + (i % 2) * 14;
          const x = cx + Math.cos(ang) * dist;
          const y = cy + Math.sin(ang) * dist;

          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.lineTo(cx, cy);
          ctx.strokeStyle = 'rgba(147, 197, 253, 0.42)';
          ctx.lineWidth = 1.6;
          ctx.stroke();

          if (!reducedMotion) {
            const prog = (t * 0.42 + i * 0.14) % 1;
            ctx.beginPath();
            ctx.arc(x + (cx - x) * prog, y + (cy - y) * prog, 2.6, 0, Math.PI * 2);
            ctx.fillStyle = '#93C5FD';
            ctx.fill();
          }

          ctx.beginPath();
          ctx.arc(x, y, 5.5, 0, Math.PI * 2);
          ctx.fillStyle = '#FFFFFF';
          ctx.fill();
        }

        ctx.beginPath();
        ctx.arc(cx, cy, 22 + (reducedMotion ? 0 : Math.sin(t * 2) * 2.5), 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(59, 130, 246, 0.24)';
        ctx.fill();
        ctx.beginPath();
        ctx.arc(cx, cy, 16, 0, Math.PI * 2);
        ctx.fillStyle = '#3B82F6';
        ctx.fill();
        if (!reducedMotion) requestAnimationFrame(loop);
      };
      loop();
    }
  }

  // Card 2: Own Business vs Third-Party Promotion Canvas
  const ownCanvas = document.querySelector<HTMLCanvasElement>('[data-home-own]');
  if (ownCanvas && payload.own_pairs?.length) {
    const ctx = ownCanvas.getContext('2d');
    const pairs = payload.own_pairs;
    if (ctx) {
      let W = 0;
      let H = 0;
      const resize = () => {
        const r = ownCanvas.parentElement!.getBoundingClientRect();
        W = Math.max(120, r.width);
        H = Math.max(120, r.height);
        ownCanvas.width = Math.round(W * dpr);
        ownCanvas.height = Math.round(H * dpr);
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      };
      resize();
      new ResizeObserver(resize).observe(ownCanvas.parentElement!);

      const ys = [0.34, 0.51, 0.68];
      let t = 0;
      const loop = () => {
        t += reducedMotion ? 0 : 0.022;
        ctx.clearRect(0, 0, W, H);
        pairs.forEach((p, i) => {
          const y = (ys[i] ?? 0.5) * H;
          const x1 = W * 0.22;
          const x2 = W * 0.75;
          ctx.beginPath();
          ctx.moveTo(x1, y);
          ctx.lineTo(x2, y);
          ctx.strokeStyle = p.own ? '#C9352B' : '#CBD5E1';
          ctx.lineWidth = p.own ? 2.4 : 1.5;
          ctx.stroke();

          if (p.own && !reducedMotion) {
            const prog = (Math.sin(t + i) + 1) / 2;
            ctx.beginPath();
            ctx.arc(x1 + (x2 - x1) * prog, y, 3.2, 0, Math.PI * 2);
            ctx.fillStyle = '#C9352B';
            ctx.fill();
          }

          ctx.beginPath();
          ctx.arc(x1, y, 7, 0, Math.PI * 2);
          ctx.fillStyle = '#12141A';
          ctx.fill();

          ctx.beginPath();
          ctx.arc(x2, y, p.own ? 9.5 : 7, 0, Math.PI * 2);
          ctx.fillStyle = p.own ? '#C9352B' : '#94A3B8';
          ctx.fill();

          const trunc = (s: string, max: number) => (s.length > max ? s.slice(0, max - 1) + '…' : s);
          ctx.font = '600 10.5px "Onest Variable", sans-serif';
          ctx.textAlign = 'center';
          ctx.fillStyle = '#555D6B';
          ctx.fillText(trunc(p.a, 18), x1, y + 18);
          ctx.fillStyle = p.own ? '#C9352B' : '#64748B';
          ctx.fillText(trunc(p.b, 18), x2, y + 18);
        });
        if (!reducedMotion) requestAnimationFrame(loop);
      };
      loop();
    }
  }
}
mountHomeSignalCanvases();

// Delegated clicks: Citation Copy, 1-Click Promo Code Copy, and Analytics
document.addEventListener('click', event => {
  if (!(event.target instanceof Element)) return;

  const promoBtn = event.target.closest<HTMLButtonElement>('[data-copy-code]');
  if (promoBtn) {
    event.preventDefault();
    event.stopPropagation();
    const code = promoBtn.dataset.copyCode || '';
    const done = promoBtn.dataset.copiedLabel || 'Copied ✓';
    const orig = promoBtn.textContent || '';
    if (code && navigator.clipboard) {
      void navigator.clipboard.writeText(code).then(() => {
        promoBtn.textContent = done;
        window.setTimeout(() => {
          promoBtn.textContent = orig;
        }, 1600);
      });
    }
    return;
  }

  const copyBtn = event.target.closest<HTMLButtonElement>('[data-copy-citation]');
  if (copyBtn) {
    const text = copyBtn.dataset.copyCitation || '';
    const doneLabel = copyBtn.dataset.copiedLabel || 'Copied';
    const orig = copyBtn.textContent || '';
    if (text && navigator.clipboard) {
      void navigator.clipboard.writeText(text).then(() => {
        copyBtn.textContent = doneLabel;
        window.setTimeout(() => {
          copyBtn.textContent = orig;
        }, 1800);
      });
    }
    return;
  }

  const sourceLink = event.target.closest<HTMLElement>('[data-analytics-source]');
  if (sourceLink?.dataset.analyticsSource) {
    trackEvent({ event_type: 'source_click', connection_slug: sourceLink.dataset.analyticsSource });
    return;
  }

  const mapSelect = event.target.closest<HTMLElement>('[data-map-select]');
  if (mapSelect?.dataset.mapSelect?.startsWith('record=')) {
    trackEvent({ event_type: 'connection_click', connection_slug: mapSelect.dataset.mapSelect.slice('record='.length) });
  }
});

// Lazy mount full-screen Living Canvas network map
const creatorMap = document.querySelector<HTMLElement>('[data-creator-map]');
if (creatorMap) void import('./creator-map').then(({ mountCreatorMap }) => mountCreatorMap(creatorMap));

// Lazy mount 1-hop living ego-map on Creator and Brand dossiers
document.querySelectorAll<HTMLDetailsElement>('[data-ego-disclosure]').forEach(details => {
  let mounted = false;
  const mount = () => {
    if (mounted) return;
    mounted = true;
    const target = details.querySelector<HTMLElement>('[data-ego-map]');
    if (target) void import('./ego-map').then(({ mountEgoMap }) => mountEgoMap(target));
  };
  if (details.open) mount();
  details.addEventListener('toggle', () => {
    if (details.open) mount();
  });
});

// Lazy mount keyboard staff review queue
const reviewQueue = document.querySelector<HTMLElement>('[data-review-queue]');
if (reviewQueue) void import('./admin-review').then(({ mountReviewQueue }) => mountReviewQueue(reviewQueue));
