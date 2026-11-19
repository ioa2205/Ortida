import { trackEvent } from './analytics';

type MapNodeData = {
  id: string;
  label: string;
  initials: string;
  kind: string;
  kind_label: string;
  sector?: string;
  sector_label?: string;
  risk_level?: string;
  high_risk?: boolean;
  platform?: string;
  specialty?: string;
  year_span?: string;
  first_date?: string;
  record_count: number;
  counterpart_count: number;
  disclosed_count: number;
  own_count: number;
  promo_count: number;
  is_wave_brand?: boolean;
  url?: string;
  degree: number;
};

type Observation = {
  id: string;
  date: string;
  month: string;
  url: string;
  lookup: string;
  sector?: string;
  high_risk?: boolean;
  has_disclosure?: boolean;
  promo_code?: string;
};

type MapEdgeData = {
  id: string;
  source: string;
  target: string;
  kind: string;
  kind_label?: string;
  sector?: string;
  high_risk?: boolean;
  is_own?: boolean;
  has_disclosure?: boolean;
  has_promo?: boolean;
  promo_codes?: string[];
  earliest_date?: string;
  records: Observation[];
};

type MapData = {
  months: string[];
  nodes: MapNodeData[];
  edges: MapEdgeData[];
};

type SimNode = MapNodeData & {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  phase: number;
  visible: boolean;
  bloom: number; // 0..1 ripple when appearing in timeline
};

type SimEdge = MapEdgeData & {
  src: SimNode;
  dst: SimNode;
  visibleCount: number;
  visible: boolean;
  isNewThisMonth: boolean;
};

const PLATFORM_COLORS: Record<string, string> = {
  telegram: '#38BDF8',
  youtube: '#F87171',
  instagram: '#F472B6',
  tiktok: '#A78BFA',
};

function nodeColor(n: MapNodeData): string {
  if (n.high_risk || n.kind === 'investigated') return '#E0483E';
  if (n.kind === 'creator') return '#F8FAFC';
  if (n.own_count > 0) return '#F59E0B';
  if (n.kind === 'learning_center' || n.kind === 'it_course' || n.kind === 'educator') return '#10B981';
  if (n.kind === 'media' || n.kind === 'event') return '#A78BFA';
  return '#3B82F6';
}

function edgeColor(e: MapEdgeData): string {
  if (e.is_own) return '#F59E0B';
  if (e.high_risk) return '#E0483E';
  if (e.has_promo) return '#C084FC';
  if (e.has_disclosure) return '#10B981';
  return '#60A5FA';
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

export async function mountCreatorMap(root: HTMLElement) {
  const canvas = document.querySelector<HTMLCanvasElement>('#creator-network');
  const raw = document.querySelector('#creator-map-data')?.textContent;
  if (!canvas || !raw) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const graph: MapData = JSON.parse(raw);
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Build simulation nodes & edges
  const nodes: SimNode[] = graph.nodes.map((n, idx) => {
    const angle = idx * Math.PI * (3 - Math.sqrt(5));
    const spread = 68 * Math.sqrt(idx + 1);
    const baseR = n.kind === 'creator'
      ? clamp(12 + Math.sqrt(n.degree) * 4.2, 12, 26)
      : clamp(13 + Math.sqrt(n.degree) * 5.4, 13, 32);
    return {
      ...n,
      x: Math.cos(angle) * spread,
      y: Math.sin(angle) * spread,
      vx: 0,
      vy: 0,
      r: baseR,
      phase: idx * 0.63,
      visible: true,
      bloom: 0,
    };
  });
  const nodeById = new Map(nodes.map(n => [n.id, n]));

  const edges: SimEdge[] = [];
  for (const e of graph.edges) {
    const src = nodeById.get(e.source);
    const dst = nodeById.get(e.target);
    if (!src || !dst) continue;
    edges.push({
      ...e,
      src,
      dst,
      visibleCount: e.records.length,
      visible: true,
      isNewThisMonth: false,
    });
  }

  // Adjacency list for neighborhood spotlight & BFS shortest path
  const adj = new Map<string, Array<{ neighbor: string; edge: SimEdge }>>();
  for (const n of nodes) adj.set(n.id, []);
  for (const e of edges) {
    adj.get(e.source)?.push({ neighbor: e.target, edge: e });
    adj.get(e.target)?.push({ neighbor: e.source, edge: e });
  }

  // Run fast deterministic force layout before first paint so hubs spread gracefully across the canvas
  const runStaticLayout = (iterations: number) => {
    const nLen = nodes.length;
    for (let iter = 0; iter < iterations; iter++) {
      const alpha = 1 - iter / iterations;
      const repulse = 18500 * (0.35 + alpha * 0.65);

      for (let i = 0; i < nLen; i++) {
        const a = nodes[i];
        for (let j = i + 1; j < nLen; j++) {
          const b = nodes[j];
          const dx = b.x - a.x || 0.01;
          const dy = b.y - a.y || 0.01;
          const distSq = dx * dx + dy * dy + 420;
          const dist = Math.sqrt(distSq);
          const minSep = a.r + b.r + 82;
          let force = repulse / distSq;
          if (dist < minSep) force += (minSep - dist) * 0.34;
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          a.vx -= fx;
          a.vy -= fy;
          b.vx += fx;
          b.vy += fy;
        }
      }

      for (const e of edges) {
        const dx = e.dst.x - e.src.x;
        const dy = e.dst.y - e.src.y;
        const dist = Math.hypot(dx, dy) || 1;
        const ideal = 175 + (e.src.r + e.dst.r) * 2.1;
        const pull = (dist - ideal) * 0.042;
        const fx = (dx / dist) * pull;
        const fy = (dy / dist) * pull;
        e.src.vx += fx;
        e.src.vy += fy;
        e.dst.vx -= fx;
        e.dst.vy -= fy;
      }

      // Gentle radial gravity keeps disconnected islands within view without bunching the center
      for (const n of nodes) {
        const grav = n.degree >= 5 ? 0.0085 : 0.0028;
        n.vx -= n.x * grav;
        n.vy -= n.y * grav;
        n.vx *= 0.84;
        n.vy *= 0.84;
        n.x += clamp(n.vx, -36, 36);
        n.y += clamp(n.vy, -36, 36);
      }
    }
    for (const n of nodes) {
      n.vx = 0;
      n.vy = 0;
    }
  };
  runStaticLayout(230);

  // Camera state (world -> screen: sx = (wx - camX) * zoom + W/2)
  let W = 0;
  let H = 0;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let camX = 0;
  let camY = 0;
  let zoom = 0.85;
  let targetCamX = 0;
  let targetCamY = 0;
  let targetZoom = 0.85;

  const resize = () => {
    const rect = canvas.getBoundingClientRect();
    W = Math.max(1, rect.width);
    H = Math.max(1, rect.height);
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  new ResizeObserver(resize).observe(canvas);

  const worldToScreen = (wx: number, wy: number) => ({
    x: (wx - camX) * zoom + W / 2,
    y: (wy - camY) * zoom + H / 2,
  });
  const screenToWorld = (sx: number, sy: number) => ({
    x: (sx - W / 2) / zoom + camX,
    y: (sy - H / 2) / zoom + camY,
  });

  // UI elements
  const inspector = root.querySelector<HTMLElement>('[data-map-inspector]')!;
  const closeTpl = document.querySelector<HTMLTemplateElement>('#map-close-control')!;
  const search = document.querySelector<HTMLInputElement>('#map-search-input')!;
  const suggestions = document.querySelector<HTMLUListElement>('#map-search-results')!;
  const choices = Array.from(suggestions.querySelectorAll<HTMLLIElement>('li'));
  const sectorSelect = root.querySelector<HTMLSelectElement>('[data-map-sector]');
  const emptyNotice = root.querySelector<HTMLElement>('.map-empty-notice');
  const visibleNodesEl = root.querySelector<HTMLElement>('[data-visible-nodes]');
  const visibleRecordsEl = root.querySelector<HTMLElement>('[data-visible-records]');

  // Timeline elements
  const playBtn = root.querySelector<HTMLButtonElement>('[data-map-play]');
  const scrubber = root.querySelector<HTMLInputElement>('[data-map-scrubber]');
  const timeReadout = root.querySelector<HTMLElement>('[data-map-time-readout]');
  const allTimeBtn = root.querySelector<HTMLButtonElement>('[data-map-all-time]');

  // Path finder elements
  const pathBtn = root.querySelector<HTMLButtonElement>('[data-map-path-toggle]');
  const pathBanner = root.querySelector<HTMLElement>('[data-map-path-banner]');
  const pathStatus = root.querySelector<HTMLElement>('[data-map-path-status]');
  const pathClearBtn = root.querySelector<HTMLButtonElement>('[data-map-path-clear]');

  const panels = new Map(
    Array.from(document.querySelectorAll<HTMLTemplateElement>('template[data-map-panel]'), p => [
      p.dataset.mapPanel!,
      p,
    ]),
  );
  const recordEdges = new Map(edges.flatMap(e => e.records.map(r => [r.id, e.id])));

  // Interactive state
  let lens = 'all';
  let sector = '';
  let focusNodeId = '';
  let selectedKey = '';
  let hoveredNode: SimNode | null = null;
  let hoveredEdge: SimEdge | null = null;
  let draggingNode: SimNode | null = null;
  let isPanning = false;
  let panStartX = 0;
  let panStartY = 0;
  let pointerMoved = false;
  let pointerScreenX = 0;
  let pointerScreenY = 0;

  // Timeline playback state
  const months = graph.months || [];
  let timelineIdx = -1; // -1 means all time
  let isPlaying = false;
  let playTimer = 0;

  // Path finder state
  let pathMode = false;
  let pathStartId = '';
  let pathEndId = '';
  let pathNodeIds = new Set<string>();
  let pathEdgeIds = new Set<string>();
  let pathSequence: SimNode[] = [];

  let visibleRecordIds = new Set<string>();
  let suggestionIndex = -1;

  const normalized = (val: string) =>
    val.normalize('NFKC').toLowerCase().trim().replace(/[ʻ‘’ʼ`´]/g, "'");

  const fitNodes = (subset: SimNode[], immediate = false, maxZ = 1.45) => {
    const list = subset.filter(n => n.visible);
    if (!list.length) return;
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const n of list) {
      minX = Math.min(minX, n.x - n.r - 40);
      maxX = Math.max(maxX, n.x + n.r + 40);
      minY = Math.min(minY, n.y - n.r - 40);
      maxY = Math.max(maxY, n.y + n.r + 40);
    }
    const bw = Math.max(160, maxX - minX);
    const bh = Math.max(160, maxY - minY);
    const padX = root.classList.contains('has-selection') ? 420 : 120;
    const availW = Math.max(240, W - padX);
    const availH = Math.max(240, H - 170);
    targetZoom = clamp(Math.min(availW / bw, availH / bh), 0.36, maxZ);
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    // Slight left offset if inspector drawer is open
    const drawerShift = root.classList.contains('has-selection') && W > 960 ? 185 / targetZoom : 0;
    targetCamX = cx + drawerShift;
    targetCamY = cy;
    if (immediate) {
      camX = targetCamX;
      camY = targetCamY;
      zoom = targetZoom;
    }
  };

  // Initial camera focuses cleanly on the vibrant hub core so labels are immediately readable!
  const focusCoreHubs = (immediate = false) => {
    const hubs = nodes.filter(n => n.visible && (n.degree >= 3 || n.is_wave_brand));
    if (hubs.length >= 4) {
      fitNodes(hubs, immediate, 1.05);
    } else {
      fitNodes(nodes, immediate, 1.15);
    }
  };

  const applyFilters = () => {
    const cutoffMonth = timelineIdx >= 0 && timelineIdx < months.length ? months[timelineIdx] : '';
    const prevVisibleNodes = new Set(nodes.filter(n => n.visible).map(n => n.id));
    visibleRecordIds = new Set();

    for (const e of edges) {
      const matching = e.records.filter(r => {
        if (sector && (r.sector || e.sector) !== sector) return false;
        if (focusNodeId && e.source !== focusNodeId && e.target !== focusNodeId) return false;
        if (lens === 'own' && !e.is_own) return false;
        if (lens === 'promos' && !r.promo_code) return false;
        if (lens === 'disclosed' && !r.has_disclosure) return false;
        if (lens === 'waves' && !e.dst.is_wave_brand && !e.src.is_wave_brand) return false;
        if (cutoffMonth) {
          if (!r.month || r.month > cutoffMonth) return false;
        }
        return true;
      });
      e.visibleCount = matching.length;
      e.visible = matching.length > 0;
      e.isNewThisMonth = Boolean(cutoffMonth && matching.some(r => r.month === cutoffMonth));
      for (const r of matching) visibleRecordIds.add(r.id);
    }

    const activeNodeIds = new Set<string>();
    for (const e of edges) {
      if (e.visible) {
        activeNodeIds.add(e.source);
        activeNodeIds.add(e.target);
      }
    }

    let visNodeCount = 0;
    for (const n of nodes) {
      n.visible = activeNodeIds.has(n.id);
      if (n.visible) {
        visNodeCount += 1;
        if (cutoffMonth && !prevVisibleNodes.has(n.id)) {
          n.bloom = 1;
        }
      }
    }

    if (visibleNodesEl) visibleNodesEl.textContent = String(visNodeCount);
    if (visibleRecordsEl) visibleRecordsEl.textContent = String(visibleRecordIds.size);
    if (emptyNotice) emptyNotice.hidden = visibleRecordIds.size > 0;

    root.querySelectorAll<HTMLButtonElement>('[data-map-lens]').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.mapLens === lens));
    });
    updateInspectorRecords();
  };

  const updateInspectorRecords = () => {
    inspector.querySelectorAll<HTMLElement>('[data-record-id]').forEach(el => {
      const row = el.closest('li') ?? el;
      row.hidden = !visibleRecordIds.has(el.dataset.recordId!);
    });
  };

  // BFS Shortest Path Finder between any two visible nodes
  const computeShortestPath = (startId: string, endId: string) => {
    pathNodeIds = new Set();
    pathEdgeIds = new Set();
    pathSequence = [];
    if (!startId || !endId || startId === endId) return;

    const queue: string[] = [startId];
    const parent = new Map<string, { prev: string; edge: SimEdge } | null>([[startId, null]]);
    while (queue.length) {
      const curr = queue.shift()!;
      if (curr === endId) break;
      for (const { neighbor, edge } of adj.get(curr) ?? []) {
        if (!edge.visible || parent.has(neighbor)) continue;
        parent.set(neighbor, { prev: curr, edge });
        queue.push(neighbor);
      }
    }

    if (!parent.has(endId)) {
      if (pathStatus) pathStatus.textContent = pathBanner?.dataset.noneLabel ?? 'No path found.';
      return;
    }

    let cur: string | null = endId;
    const revNodes: SimNode[] = [];
    while (cur) {
      const node = nodeById.get(cur);
      if (node) {
        pathNodeIds.add(cur);
        revNodes.push(node);
      }
      const step = parent.get(cur);
      if (step) {
        pathEdgeIds.add(step.edge.id);
        cur = step.prev;
      } else {
        cur = null;
      }
    }
    pathSequence = revNodes.reverse();
    const hops = Math.max(0, pathSequence.length - 1);
    const stepsWord = pathBanner?.dataset.stepsLabel ?? 'steps';
    const chain = pathSequence.map(n => n.label).join(' → ');
    if (pathStatus) pathStatus.textContent = `${chain} (${hops} ${stepsWord})`;
    fitNodes(pathSequence, false, 1.35);
  };

  const clearPath = (exitMode = false) => {
    pathStartId = '';
    pathEndId = '';
    pathNodeIds.clear();
    pathEdgeIds.clear();
    pathSequence = [];
    if (exitMode) pathMode = false;
    if (pathBtn) pathBtn.setAttribute('aria-pressed', String(pathMode));
    if (pathBanner) pathBanner.hidden = !pathMode;
    if (pathMode && pathStatus) pathStatus.textContent = pathBanner?.dataset.pickALabel ?? '';
  };

  const showSelection = (key: string, animateCamera = true) => {
    const panel = key ? panels.get(key) : undefined;
    selectedKey = panel ? key : '';
    root.classList.toggle('has-selection', Boolean(panel));
    inspector.replaceChildren();
    if (panel) {
      inspector.append(closeTpl.content.cloneNode(true), panel.content.cloneNode(true));
      updateInspectorRecords();
    }
    if (animateCamera) {
      if (selectedKey.startsWith('node=')) {
        const nid = selectedKey.slice('node='.length);
        const node = nodeById.get(nid);
        if (node && node.visible) {
          const cluster = [node, ...(adj.get(nid) ?? []).filter(x => x.edge.visible).map(x => nodeById.get(x.neighbor)!)].filter(Boolean);
          fitNodes(cluster, false, 1.35);
        }
      } else if (selectedKey.startsWith('connection=') || selectedKey.startsWith('record=')) {
        const eid = selectedKey.startsWith('record=')
          ? recordEdges.get(selectedKey.slice('record='.length)) ?? ''
          : selectedKey.slice('connection='.length);
        const edge = edges.find(e => e.id === eid);
        if (edge) fitNodes([edge.src, edge.dst], false, 1.4);
      }
    }
  };

  const select = (key: string, animateCamera = true) => {
    const hash = key ? `#${key}` : location.pathname + location.search;
    if (location.hash !== (key ? hash : '')) history.pushState(null, '', hash);
    showSelection(key, animateCamera);
  };

  // Timeline playback controller
  const setTimelineIndex = (idx: number) => {
    timelineIdx = idx;
    if (scrubber) scrubber.value = String(idx < 0 ? months.length - 1 : idx);
    if (timeReadout) {
      timeReadout.textContent =
        idx < 0 || idx >= months.length
          ? (timeReadout.dataset.allLabel ?? 'All')
          : months[idx];
    }
    applyFilters();
  };

  const stopPlayback = () => {
    isPlaying = false;
    if (playTimer) window.clearInterval(playTimer);
    playTimer = 0;
    if (playBtn) {
      playBtn.setAttribute('aria-pressed', 'false');
      playBtn.textContent = '▶';
    }
  };

  const startPlayback = () => {
    if (!months.length) return;
    isPlaying = true;
    if (playBtn) {
      playBtn.setAttribute('aria-pressed', 'true');
      playBtn.textContent = '❚❚';
    }
    if (timelineIdx < 0 || timelineIdx >= months.length - 1) {
      // Start around the last 20 active months so playback is crisp & punchy
      const startAt = Math.max(0, months.length - 20);
      setTimelineIndex(startAt);
    }
    fitNodes(nodes, false, 0.9);
    playTimer = window.setInterval(() => {
      if (timelineIdx >= months.length - 1) {
        stopPlayback();
        return;
      }
      setTimelineIndex(timelineIdx + 1);
    }, 620);
  };

  playBtn?.addEventListener('click', () => {
    if (isPlaying) stopPlayback();
    else startPlayback();
  });

  scrubber?.addEventListener('input', () => {
    stopPlayback();
    setTimelineIndex(Number(scrubber.value));
  });

  allTimeBtn?.addEventListener('click', () => {
    stopPlayback();
    setTimelineIndex(-1);
    focusCoreHubs(false);
  });

  // Path finder toggle
  pathBtn?.addEventListener('click', () => {
    pathMode = !pathMode;
    clearPath(false);
    pathBtn.setAttribute('aria-pressed', String(pathMode));
    if (pathBanner) pathBanner.hidden = !pathMode;
    if (pathMode && pathStatus) pathStatus.textContent = pathBanner?.dataset.pickALabel ?? '';
  });
  pathClearBtn?.addEventListener('click', () => clearPath(true));

  // Story lenses & sector filter
  root.querySelectorAll<HTMLButtonElement>('[data-map-lens]').forEach(btn => {
    btn.addEventListener('click', () => {
      lens = btn.dataset.mapLens ?? 'all';
      focusNodeId = '';
      clearPath(true);
      select('', false);
      trackEvent({ event_type: 'filter_apply', metadata: { lens } });
      applyFilters();
      if (lens === 'all') focusCoreHubs(false);
      else fitNodes(nodes, false, 1.35);
    });
  });

  sectorSelect?.addEventListener('change', () => {
    sector = sectorSelect.value;
    focusNodeId = '';
    select('', false);
    applyFilters();
    fitNodes(nodes, false, 1.35);
  });

  // Zoom controls
  root.querySelectorAll<HTMLButtonElement>('[data-map-zoom]').forEach(btn => {
    btn.addEventListener('click', () => {
      const action = btn.dataset.mapZoom;
      if (action === 'fit') {
        focusNodeId = '';
        applyFilters();
        fitNodes(nodes, false, 1.15);
      } else if (action === 'in') {
        targetZoom = clamp(targetZoom * 1.35, 0.28, 3.2);
      } else if (action === 'out') {
        targetZoom = clamp(targetZoom * 0.74, 0.28, 3.2);
      }
    });
  });

  // Search combobox inside floating top-left pill
  const refreshSearch = () => {
    const term = normalized(search.value).replace(/^@/, '');
    let count = 0;
    for (const c of choices) {
      const ok = Boolean(term && c.dataset.searchKey?.includes(term) && count < 8);
      c.hidden = !ok;
      if (ok) count += 1;
    }
    suggestions.hidden = count === 0;
    search.setAttribute('aria-expanded', String(count > 0));
    suggestionIndex = -1;
    choices.forEach(c => c.querySelector('a')?.setAttribute('aria-selected', 'false'));
  };

  search.addEventListener('input', refreshSearch);
  search.addEventListener('focus', refreshSearch);
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      suggestions.hidden = true;
      return;
    }
    if (suggestions.hidden) return;
    const vis = choices.filter(c => !c.hidden);
    if (!vis.length) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      suggestionIndex = (suggestionIndex + (event.key === 'ArrowDown' ? 1 : -1) + vis.length) % vis.length;
      choices.forEach(c => c.querySelector('a')?.setAttribute('aria-selected', 'false'));
      vis[suggestionIndex]?.querySelector('a')?.setAttribute('aria-selected', 'true');
    } else if (event.key === 'Enter') {
      event.preventDefault();
      (vis[suggestionIndex] ?? vis[0])?.querySelector<HTMLAnchorElement>('a')?.click();
    }
  });

  // Delegated clicks for panel links, close button, focus button, and path-from-inspector
  document.addEventListener('click', event => {
    if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const focusBtn = event.target.closest<HTMLButtonElement>('[data-map-focus]');
    if (focusBtn) {
      const nid = focusBtn.dataset.mapFocus ?? '';
      focusNodeId = focusNodeId === nid ? '' : nid;
      applyFilters();
      fitNodes(nodes, false, 1.35);
      return;
    }
    const pathFromBtn = event.target.closest<HTMLButtonElement>('[data-map-path-from]');
    if (pathFromBtn) {
      const nid = pathFromBtn.dataset.mapPathFrom ?? '';
      pathMode = true;
      pathStartId = nid;
      pathEndId = '';
      pathNodeIds.clear();
      pathEdgeIds.clear();
      if (pathBtn) pathBtn.setAttribute('aria-pressed', 'true');
      if (pathBanner) pathBanner.hidden = false;
      const startNode = nodeById.get(nid);
      if (pathStatus) pathStatus.textContent = `${startNode?.label ?? ''} → ${pathBanner?.dataset.pickBLabel ?? ''}`;
      select('', false);
      return;
    }
    const selEl = event.target.closest<HTMLElement>('[data-map-select]');
    if (!selEl) return;
    event.preventDefault();
    const key = selEl.dataset.mapSelect ?? '';
    if (suggestions.contains(selEl)) {
      search.value = '';
      suggestions.hidden = true;
      if (pathMode && key.startsWith('node=')) {
        const nid = key.slice('node='.length);
        if (!pathStartId) {
          pathStartId = nid;
          if (pathStatus) pathStatus.textContent = `${nodeById.get(nid)?.label ?? ''} → ${pathBanner?.dataset.pickBLabel ?? ''}`;
        } else {
          pathEndId = nid;
          computeShortestPath(pathStartId, pathEndId);
        }
        return;
      }
    }
    select(key);
  });

  // Hit-testing helpers
  const pickNode = (sx: number, sy: number): SimNode | null => {
    const w = screenToWorld(sx, sy);
    let best: SimNode | null = null;
    let bestDist = Infinity;
    for (const n of nodes) {
      if (!n.visible) continue;
      const d = Math.hypot(n.x - w.x, n.y - w.y);
      const hitR = n.r + 10 / zoom;
      if (d <= hitR && d < bestDist) {
        best = n;
        bestDist = d;
      }
    }
    return best;
  };

  const pickEdge = (sx: number, sy: number): SimEdge | null => {
    const w = screenToWorld(sx, sy);
    const thresh = 9 / zoom;
    let best: SimEdge | null = null;
    let bestDist = thresh;
    for (const e of edges) {
      if (!e.visible) continue;
      const ax = e.src.x;
      const ay = e.src.y;
      const bx = e.dst.x;
      const by = e.dst.y;
      const dx = bx - ax;
      const dy = by - ay;
      const lenSq = dx * dx + dy * dy || 1;
      const t = clamp(((w.x - ax) * dx + (w.y - ay) * dy) / lenSq, 0, 1);
      const d = Math.hypot(w.x - (ax + t * dx), w.y - (ay + t * dy));
      if (d < bestDist) {
        bestDist = d;
        best = e;
      }
    }
    return best;
  };

  // Pointer & wheel interaction
  canvas.addEventListener('pointerdown', event => {
    const rect = canvas.getBoundingClientRect();
    const sx = event.clientX - rect.left;
    const sy = event.clientY - rect.top;
    pointerMoved = false;
    panStartX = sx;
    panStartY = sy;

    const hit = pickNode(sx, sy);
    if (hit) {
      draggingNode = hit;
      canvas.setPointerCapture(event.pointerId);
      canvas.classList.add('is-dragging');
    } else {
      isPanning = true;
      canvas.setPointerCapture(event.pointerId);
      canvas.classList.add('is-dragging');
    }
  });

  canvas.addEventListener('pointermove', event => {
    const rect = canvas.getBoundingClientRect();
    const sx = event.clientX - rect.left;
    const sy = event.clientY - rect.top;
    pointerScreenX = sx;
    pointerScreenY = sy;

    if (draggingNode) {
      if (Math.hypot(sx - panStartX, sy - panStartY) > 4) pointerMoved = true;
      const w = screenToWorld(sx, sy);
      const dx = w.x - draggingNode.x;
      const dy = w.y - draggingNode.y;
      draggingNode.x = w.x;
      draggingNode.y = w.y;
      // Elastic spring pull on immediate neighbors!
      for (const { neighbor, edge } of adj.get(draggingNode.id) ?? []) {
        if (!edge.visible) continue;
        const nb = nodeById.get(neighbor);
        if (nb) {
          nb.vx += dx * 0.09;
          nb.vy += dy * 0.09;
        }
      }
      return;
    }

    if (isPanning) {
      const dx = sx - panStartX;
      const dy = sy - panStartY;
      if (Math.hypot(dx, dy) > 3) pointerMoved = true;
      camX -= dx / zoom;
      camY -= dy / zoom;
      targetCamX = camX;
      targetCamY = camY;
      panStartX = sx;
      panStartY = sy;
      return;
    }

    hoveredNode = pickNode(sx, sy);
    hoveredEdge = hoveredNode ? null : pickEdge(sx, sy);
    canvas.classList.toggle('is-hovering', Boolean(hoveredNode || hoveredEdge));
  });

  canvas.addEventListener('pointerup', event => {
    const rect = canvas.getBoundingClientRect();
    const sx = event.clientX - rect.left;
    const sy = event.clientY - rect.top;
    const wasDragging = draggingNode;
    draggingNode = null;
    isPanning = false;
    canvas.classList.remove('is-dragging');
    if (canvas.hasPointerCapture(event.pointerId)) canvas.releasePointerCapture(event.pointerId);

    if (!pointerMoved) {
      const hitNode = wasDragging ?? pickNode(sx, sy);
      if (hitNode) {
        if (pathMode) {
          if (!pathStartId) {
            pathStartId = hitNode.id;
            if (pathStatus) pathStatus.textContent = `${hitNode.label} → ${pathBanner?.dataset.pickBLabel ?? ''}`;
          } else {
            pathEndId = hitNode.id;
            computeShortestPath(pathStartId, pathEndId);
          }
          return;
        }
        trackEvent({ event_type: 'node_click', entity_slug: hitNode.id.replace(/^(creator|target)-/, '') });
        select(`node=${hitNode.id}`);
        return;
      }
      const hitEdge = pickEdge(sx, sy);
      if (hitEdge) {
        const visRecs = hitEdge.records.filter(r => visibleRecordIds.has(r.id));
        if (visRecs[0]) trackEvent({ event_type: 'connection_click', connection_slug: visRecs[0].id });
        select(visRecs.length === 1 ? `record=${visRecs[0].id}` : `connection=${hitEdge.id}`);
        return;
      }
      if (selectedKey) select('', false);
    }
  });

  canvas.addEventListener('pointerleave', () => {
    if (!draggingNode && !isPanning) {
      hoveredNode = null;
      hoveredEdge = null;
      canvas.classList.remove('is-hovering');
    }
  });

  canvas.addEventListener(
    'wheel',
    event => {
      event.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const sx = event.clientX - rect.left;
      const sy = event.clientY - rect.top;
      const before = screenToWorld(sx, sy);
      const factor = Math.exp(-event.deltaY * 0.0014);
      targetZoom = clamp(targetZoom * factor, 0.28, 3.4);
      zoom = zoom + (targetZoom - zoom) * 0.55;
      const after = screenToWorld(sx, sy);
      camX += before.x - after.x;
      camY += before.y - after.y;
      targetCamX = camX;
      targetCamY = camY;
    },
    { passive: false },
  );

  // Determine highlighted set (from hover, selection, or shortest path)
  const getSpotlight = () => {
    if (pathNodeIds.size > 0) {
      return { active: true, nodes: pathNodeIds, edges: pathEdgeIds, isPath: true };
    }
    const focalNode =
      hoveredNode ??
      (selectedKey.startsWith('node=') ? nodeById.get(selectedKey.slice('node='.length)) ?? null : null);
    if (focalNode) {
      const nSet = new Set<string>([focalNode.id]);
      const eSet = new Set<string>();
      for (const { neighbor, edge } of adj.get(focalNode.id) ?? []) {
        if (!edge.visible) continue;
        nSet.add(neighbor);
        eSet.add(edge.id);
      }
      return { active: true, nodes: nSet, edges: eSet, isPath: false };
    }
    const focalEdge =
      hoveredEdge ??
      (selectedKey.startsWith('connection=')
        ? edges.find(e => e.id === selectedKey.slice('connection='.length)) ?? null
        : selectedKey.startsWith('record=')
          ? edges.find(e => e.id === recordEdges.get(selectedKey.slice('record='.length))) ?? null
          : null);
    if (focalEdge) {
      return {
        active: true,
        nodes: new Set([focalEdge.source, focalEdge.target]),
        edges: new Set([focalEdge.id]),
        isPath: false,
      };
    }
    return { active: false, nodes: new Set<string>(), edges: new Set<string>(), isPath: false };
  };

  // Main 60fps render loop
  let tickTime = 0;
  const render = () => {
    tickTime += reducedMotion ? 0 : 0.015;

    // Smooth camera easing
    camX += (targetCamX - camX) * 0.12;
    camY += (targetCamY - camY) * 0.12;
    zoom += (targetZoom - zoom) * 0.14;

    // Settle elastic velocities from dragging + decay bloom ripples
    for (const n of nodes) {
      if (n !== draggingNode && (Math.abs(n.vx) > 0.02 || Math.abs(n.vy) > 0.02)) {
        n.x += n.vx;
        n.y += n.vy;
        n.vx *= 0.86;
        n.vy *= 0.86;
      }
      if (n.bloom > 0.01) n.bloom *= 0.94;
      else n.bloom = 0;
    }

    ctx.clearRect(0, 0, W, H);
    const spot = getSpotlight();

    // Soft ambient radial glows behind major visible brand hubs
    for (const n of nodes) {
      if (!n.visible || n.degree < 3) continue;
      const dimmed = spot.active && !spot.nodes.has(n.id);
      if (dimmed) continue;
      const driftX = reducedMotion ? 0 : Math.sin(tickTime + n.phase) * 2.2;
      const driftY = reducedMotion ? 0 : Math.cos(tickTime * 0.85 + n.phase) * 2.2;
      const p = worldToScreen(n.x + driftX, n.y + driftY);
      const rad = n.r * zoom * 3.1;
      if (p.x + rad < 0 || p.x - rad > W || p.y + rad < 0 || p.y - rad > H) continue;
      const grad = ctx.createRadialGradient(p.x, p.y, 2, p.x, p.y, rad);
      const glowRgb = n.high_risk ? '224,72,62' : n.own_count > 0 ? '245,158,11' : '59,130,246';
      grad.addColorStop(0, `rgba(${glowRgb}, 0.22)`);
      grad.addColorStop(1, `rgba(${glowRgb}, 0)`);
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
      ctx.fill();
    }

    // Draw edges + animated directional signal particles
    edges.forEach((e, idx) => {
      if (!e.visible) return;
      const isLit = !spot.active || spot.edges.has(e.id);
      const isPathEdge = spot.isPath && spot.edges.has(e.id);
      const sDriftX = reducedMotion ? 0 : Math.sin(tickTime + e.src.phase) * 2.2;
      const sDriftY = reducedMotion ? 0 : Math.cos(tickTime * 0.85 + e.src.phase) * 2.2;
      const dDriftX = reducedMotion ? 0 : Math.sin(tickTime + e.dst.phase) * 2.2;
      const dDriftY = reducedMotion ? 0 : Math.cos(tickTime * 0.85 + e.dst.phase) * 2.2;
      const a = worldToScreen(e.src.x + sDriftX, e.src.y + sDriftY);
      const b = worldToScreen(e.dst.x + dDriftX, e.dst.y + dDriftY);

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      const col = isPathEdge ? '#FACC15' : edgeColor(e);
      ctx.strokeStyle = col;
      ctx.globalAlpha = isPathEdge ? 0.96 : isLit ? (e.isNewThisMonth ? 0.92 : 0.42) : 0.06;
      ctx.lineWidth = isPathEdge ? 3.4 : e.isNewThisMonth ? 2.6 : clamp(1.1 + Math.log2(e.visibleCount + 1) * 0.65, 1.1, 3);
      ctx.stroke();

      // Traveling directional particle pulse (Creator -> Brand, or bidirectional on Own Business!)
      if (!reducedMotion && isLit && (spot.active || e.visibleCount >= 2 || e.is_own || e.isNewThisMonth || idx % 2 === 0)) {
        const speed = isPathEdge ? 0.72 : spot.active ? 0.56 : 0.34;
        const rawP = (tickTime * speed + idx * 0.17) % 1;
        const prog = e.is_own ? (Math.sin(tickTime * 1.8 + idx) + 1) / 2 : rawP;
        const px = a.x + (b.x - a.x) * prog;
        const py = a.y + (b.y - a.y) * prog;
        ctx.globalAlpha = isPathEdge ? 1 : 0.92;
        ctx.beginPath();
        ctx.arc(px, py, isPathEdge ? 3.8 : 2.5, 0, Math.PI * 2);
        ctx.fillStyle = isPathEdge ? '#FEF08A' : e.is_own ? '#FCD34D' : '#BFDBFE';
        ctx.fill();
      }
      ctx.restore();
    });

    // Draw nodes, monograms, platform pips, and zoom-adaptive labels
    for (const n of nodes) {
      if (!n.visible) continue;
      const isLit = !spot.active || spot.nodes.has(n.id);
      const isFocused = hoveredNode === n || selectedKey === `node=${n.id}` || pathStartId === n.id || pathEndId === n.id;
      const driftX = reducedMotion ? 0 : Math.sin(tickTime + n.phase) * 2.2;
      const driftY = reducedMotion ? 0 : Math.cos(tickTime * 0.85 + n.phase) * 2.2;
      const p = worldToScreen(n.x + driftX, n.y + driftY);
      const sr = n.r * zoom;
      if (p.x + sr + 140 < 0 || p.x - sr - 140 > W || p.y + sr + 60 < 0 || p.y - sr - 60 > H) continue;

      ctx.save();
      ctx.globalAlpha = isLit ? 1 : 0.12;

      // Timeline entrance bloom ripple
      if (n.bloom > 0.02) {
        const ringR = sr + (1 - n.bloom) * 34;
        ctx.beginPath();
        ctx.arc(p.x, p.y, ringR, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(96, 165, 250, ${n.bloom * 0.85})`;
        ctx.lineWidth = 2.4;
        ctx.stroke();
      }

      // Soft breathing halo for wave hubs / own businesses / focused node
      if (isFocused || n.is_wave_brand || n.own_count > 0 || n.high_risk) {
        const pulse = reducedMotion ? 0 : Math.sin(tickTime * 2.1 + n.phase) * 2;
        ctx.beginPath();
        ctx.arc(p.x, p.y, sr + (isFocused ? 7 : 4.5) + pulse, 0, Math.PI * 2);
        ctx.fillStyle = isFocused
          ? 'rgba(255, 255, 255, 0.22)'
          : n.high_risk
            ? 'rgba(224, 72, 62, 0.24)'
            : n.own_count > 0
              ? 'rgba(245, 158, 11, 0.24)'
              : 'rgba(96, 165, 250, 0.18)';
        ctx.fill();
      }

      // Main circle
      ctx.beginPath();
      ctx.arc(p.x, p.y, sr, 0, Math.PI * 2);
      ctx.fillStyle = nodeColor(n);
      ctx.fill();

      // Monogram initials inside larger circles
      if (sr >= 11) {
        ctx.font = `700 ${Math.round(clamp(sr * 0.62, 8, 14))}px "Onest Variable", sans-serif`;
        ctx.fillStyle = n.kind === 'creator' ? '#111318' : '#FFFFFF';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(n.initials, p.x, p.y + 0.5);
      }

      // Platform indicator micro-dot on creators
      if (n.kind === 'creator' && n.platform && PLATFORM_COLORS[n.platform] && sr >= 9) {
        ctx.beginPath();
        ctx.arc(p.x + sr * 0.72, p.y - sr * 0.72, clamp(sr * 0.28, 3, 5.5), 0, Math.PI * 2);
        ctx.fillStyle = PLATFORM_COLORS[n.platform];
        ctx.fill();
      }

      // Zoom-adaptive crisp labels with collision-free spacing (top hubs immediately legible, details on zoom/hover!)
      const showLabel =
        isFocused ||
        (spot.active && spot.nodes.has(n.id)) ||
        n.degree >= 7 ||
        (n.is_wave_brand && n.counterpart_count >= 3) ||
        (zoom >= 0.78 && n.degree >= 4) ||
        (zoom >= 1.05 && n.degree >= 2) ||
        zoom >= 1.35;

      if (showLabel) {
        const fontSize = isFocused || n.degree >= 5 ? 13 : 11.5;
        ctx.font = `${isFocused || n.degree >= 4 ? 700 : 500} ${fontSize}px "Onest Variable", sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        const labelY = p.y + sr + 7;
        const tw = ctx.measureText(n.label).width;
        // Soft dark pill backing behind text so labels never clash with edges
        ctx.fillStyle = 'rgba(13, 16, 23, 0.78)';
        drawRoundedRect(ctx, p.x - tw / 2 - 6, labelY - 2, tw + 12, fontSize + 6, 6);
        ctx.fill();
        ctx.fillStyle = isFocused ? '#FFFFFF' : 'rgba(241, 245, 249, 0.94)';
        ctx.fillText(n.label, p.x, labelY + 1);
      }
      ctx.restore();
    }

    // Crisp Canvas-drawn Hover Preview Card (100% CSP-safe, zero inline styles!)
    if (hoveredNode && !draggingNode && !isPanning) {
      const cardW = 244;
      const cardH = 82;
      let cx = pointerScreenX + 18;
      let cy = pointerScreenY - cardH / 2;
      if (cx + cardW > W - 18) cx = pointerScreenX - cardW - 18;
      cy = clamp(cy, 76, H - cardH - 86);

      ctx.save();
      ctx.fillStyle = 'rgba(15, 19, 28, 0.95)';
      drawRoundedRect(ctx, cx, cy, cardW, cardH, 14);
      ctx.fill();

      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.font = '700 11px "Onest Variable", sans-serif';
      ctx.fillStyle = hoveredNode.own_count > 0 ? '#FBBF24' : '#93C5FD';
      const kicker = hoveredNode.sector_label || hoveredNode.kind_label;
      ctx.fillText(kicker.slice(0, 32), cx + 14, cy + 12);

      ctx.font = '700 14.5px "Unbounded Variable", "Onest Variable", sans-serif';
      ctx.fillStyle = '#FFFFFF';
      ctx.fillText(hoveredNode.label.slice(0, 22), cx + 14, cy + 29);

      ctx.font = '500 12px "Onest Variable", sans-serif';
      ctx.fillStyle = 'rgba(226, 232, 240, 0.78)';
      const line = `${hoveredNode.record_count} · ${hoveredNode.counterpart_count} ${hoveredNode.year_span ? '· ' + hoveredNode.year_span : ''}`;
      ctx.fillText(line.trim(), cx + 14, cy + 54);
      ctx.restore();
    }

    requestAnimationFrame(render);
  };

  // Read initial URL params (?lens=waves|own|promos|disclosed, ?sector=..., ?play=1, #node=...)
  const params = new URLSearchParams(location.search);
  const initLens = params.get('lens') ?? '';
  if (['all', 'waves', 'own', 'promos', 'disclosed'].includes(initLens)) lens = initLens;
  const initSector = params.get('sector') ?? '';
  if (initSector && sectorSelect) {
    sector = initSector;
    sectorSelect.value = initSector;
  }

  applyFilters();
  if (lens === 'all' && !sector) focusCoreHubs(true);
  else fitNodes(nodes, true, 1.3);

  const initialHash = location.hash.slice(1);
  if (initialHash) showSelection(initialHash, true);

  if (params.get('play') === '1' && months.length) {
    startPlayback();
  }

  window.addEventListener('hashchange', () => showSelection(location.hash.slice(1), true));
  root.dataset.mapReady = 'true';
  requestAnimationFrame(render);
}
