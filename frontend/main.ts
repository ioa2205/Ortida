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

// Homepage instant lookup autocomplete (creators, brands, aliases, promo codes)
const lookupBox = document.querySelector<HTMLElement>('[data-lookup-box]');
if (lookupBox) {
  const input = lookupBox.querySelector<HTMLInputElement>('[data-lookup-input]');
  const list = lookupBox.querySelector<HTMLUListElement>('[data-lookup-results]');
  const items = list ? Array.from(list.querySelectorAll<HTMLLIElement>('li')) : [];
  let activeIndex = -1;

  const refresh = () => {
    if (!input || !list) return;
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

// One-click journalist citation copy on Receipt pages
document.addEventListener('click', event => {
  if (!(event.target instanceof Element)) return;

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

// Lazy mount full interactive network map
const creatorMap = document.querySelector<HTMLElement>('[data-creator-map]');
if (creatorMap) void import('./creator-map').then(({ mountCreatorMap }) => mountCreatorMap(creatorMap));

// Lazy mount collapsible 1-hop ego-map on Creator and Brand dossiers
document.querySelectorAll<HTMLDetailsElement>('[data-ego-disclosure]').forEach(details => {
  let mounted = false;
  details.addEventListener('toggle', () => {
    if (!details.open || mounted) return;
    mounted = true;
    const target = details.querySelector<HTMLElement>('[data-ego-map]');
    if (target) void import('./ego-map').then(({ mountEgoMap }) => mountEgoMap(target));
  });
});

// Lazy mount keyboard staff review queue
const reviewQueue = document.querySelector<HTMLElement>('[data-review-queue]');
if (reviewQueue) void import('./admin-review').then(({ mountReviewQueue }) => mountReviewQueue(reviewQueue));
