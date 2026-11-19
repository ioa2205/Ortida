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
  tx: number; // target layout x (smooth morphing!)
  ty: number; // target layout y
  vx: number;
  vy: number;
  r: number;
  phase: number;
  visible: boolean;
  bloom: number;
};

type SimEdge = MapEdgeData & {
  src: SimNode;
  dst: SimNode;
  curveSign: number;
  curveAmt: number;
  visibleCount: number;
  visible: boolean;
  isNewThisMonth: boolean;
};

type SectorHalo = {
  slug: string;
  label: string;
  cx: number;
  cy: number;
  radius: number;
  color: string;
  count: number;
};

type Shockwave = { x: number; y: number; r: number; maxR: number; alpha: number; color: string };
type LayoutMode = 'constellation' | 'sectors' | 'orbit';

const PLATFORM_COLORS: Record<string, string> = {
  telegram: '#38BDF8',
  youtube: '#FB7185',
  instagram: '#E879F9',
  tiktok: '#A78BFA',
};

const SECTOR_COLORS: Record<string, string> = {
  real_estate: '#3B82F6',
  fintech: '#6366F1',
  edtech: '#10B981',
  retail: '#F59E0B',
  telecom: '#06B6D4',
  auto_travel: '#EC4899',
  food: '#F97316',
  beauty: '#E879F9',
  media: '#A78BFA',
  other: '#64748B',
};

function brandCoreColor(n: MapNodeData): string {
  if (n.high_risk || n.kind === 'investigated') return '#E0483E';
  if (n.own_count > 0) return '#F59E0B';
  if (n.sector && SECTOR_COLORS[n.sector]) return SECTOR_COLORS[n.sector];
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

function quadPoint(
  ax: number,
  ay: number,
  cx: number,
  cy: number,
  bx: number,
  by: number,
  t: number,
): { x: number; y: number } {
  const mt = 1 - t;
  return {
    x: mt * mt * ax + 2 * mt * t * cx + t * t * bx,
    y: mt * mt * ay + 2 * mt * t * cy + t * t * by,
  };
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

  // Atmospheric parallax starfield (subtle spatial depth!)
  const stars = Array.from({ length: 82 }, (_, i) => ({
    x: ((i * 397) % 2400) - 1200,
    y: ((i * 263) % 1600) - 800,
    r: 0.7 + ((i * 19) % 10) * 0.14,
    a: 0.14 + ((i * 31) % 10) * 0.032,
    twinkle: i * 0.57,
  }));

  // Build simulation nodes (start near center for smooth cinematic bloom entrance!)
  const nodes: SimNode[] = graph.nodes.map((n, idx) => {
    const angle = idx * Math.PI * (3 - Math.sqrt(5));
    const spread = 85 * Math.sqrt(idx + 1);
    const baseR = n.kind === 'creator'
      ? clamp(13 + Math.sqrt(n.degree) * 4.4, 13, 27)
      : clamp(14 + Math.sqrt(n.degree) * 5.6, 14, 34);
    const initX = Math.cos(angle) * spread;
    const initY = Math.sin(angle) * spread;
    return {
      ...n,
      x: reducedMotion ? initX : initX * 0.18,
      y: reducedMotion ? initY : initY * 0.18,
      tx: initX,
      ty: initY,
      vx: 0,
      vy: 0,
      r: baseR,
      phase: idx * 0.61,
      visible: true,
      bloom: reducedMotion ? 0 : 0.9,
    };
  });
  const nodeById = new Map(nodes.map(n => [n.id, n]));

  const edges: SimEdge[] = [];
  for (let i = 0; i < graph.edges.length; i++) {
    const e = graph.edges[i];
    const src = nodeById.get(e.source);
    const dst = nodeById.get(e.target);
    if (!src || !dst) continue;
    edges.push({
      ...e,
      src,
      dst,
      curveSign: i % 2 === 0 ? 1 : -1,
      curveAmt: 0.12 + ((i * 7) % 5) * 0.028,
      visibleCount: e.records.length,
      visible: true,
      isNewThisMonth: false,
    });
  }

  const adj = new Map<string, Array<{ neighbor: string; edge: SimEdge }>>();
  for (const n of nodes) adj.set(n.id, []);
  for (const e of edges) {
    adj.get(e.source)?.push({ neighbor: e.target, edge: e });
    adj.get(e.target)?.push({ neighbor: e.source, edge: e });
  }

  // --- Compute 3 Distinct Layouts (for smooth 60fps morphing!) ---

  // 1. Constellation Layout (Generous sector-aware force equilibrium)
  const constellationPos = new Map<string, { x: number; y: number }>();
  {
    const sim = nodes.map(n => ({ id: n.id, x: n.tx, y: n.ty, vx: 0, vy: 0, r: n.r, deg: n.degree, sec: n.sector || '' }));
    const simMap = new Map(sim.map(s => [s.id, s]));
    for (let iter = 0; iter < 240; iter++) {
      const alpha = 1 - iter / 240;
      const repulse = 22000 * (0.38 + alpha * 0.62);
      for (let i = 0; i < sim.length; i++) {
        const a = sim[i];
        for (let j = i + 1; j < sim.length; j++) {
          const b = sim[j];
          const dx = b.x - a.x || 0.01;
          const dy = b.y - a.y || 0.01;
          const distSq = dx * dx + dy * dy + 520;
          const dist = Math.sqrt(distSq);
          const minSep = a.r + b.r + 92;
          let force = repulse / distSq;
          if (dist < minSep) force += (minSep - dist) * 0.36;
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          a.vx -= fx;
          a.vy -= fy;
          b.vx += fx;
          b.vy += fy;
        }
      }
      for (const e of edges) {
        const a = simMap.get(e.source)!;
        const b = simMap.get(e.target)!;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.hypot(dx, dy) || 1;
        const ideal = 190 + (a.r + b.r) * 2.3;
        const pull = (dist - ideal) * 0.044;
        const fx = (dx / dist) * pull;
        const fy = (dy / dist) * pull;
        a.vx += fx;
        a.vy += fy;
        b.vx -= fx;
        b.vy -= fy;
      }
      for (const s of sim) {
        const grav = s.deg >= 5 ? 0.008 : 0.0026;
        s.vx = (s.vx - s.x * grav) * 0.84;
        s.vy = (s.vy - s.y * grav) * 0.84;
        s.x += clamp(s.vx, -38, 38);
        s.y += clamp(s.vy, -38, 38);
      }
    }
    for (const s of sim) constellationPos.set(s.id, { x: s.x, y: s.y });
  }

  // 2. Industry Galaxy Layout (Sohalar — Clean orbital sector territories + creators in central ring!)
  const sectorPos = new Map<string, { x: number; y: number }>();
  const sectorHalos: SectorHalo[] = [];
  {
    const brandGroups = new Map<string, SimNode[]>();
    const creatorNodes: SimNode[] = [];
    for (const n of nodes) {
      if (n.kind === 'creator') {
        creatorNodes.push(n);
      } else {
        const sec = n.sector || 'other';
        const list = brandGroups.get(sec) ?? [];
        list.push(n);
        brandGroups.set(sec, list);
      }
    }

    // Place creators in an airy central galaxy ring
    creatorNodes.sort((a, b) => b.degree - a.degree);
    creatorNodes.forEach((c, idx) => {
      const ring = idx < 10 ? 0 : 1;
      const idxInRing = ring === 0 ? idx : idx - 10;
      const totalInRing = ring === 0 ? Math.min(10, creatorNodes.length) : Math.max(1, creatorNodes.length - 10);
      const rad = ring === 0 ? 155 : 295;
      const ang = (idxInRing / totalInRing) * Math.PI * 2 - Math.PI / 2;
      sectorPos.set(c.id, { x: Math.cos(ang) * rad, y: Math.sin(ang) * rad });
    });

    // Arrange non-empty industry constellations in a clean outer galactic ring
    const sortedSectors = Array.from(brandGroups.entries()).sort((a, b) => b[1].length - a[1].length);
    const outerRadius = 640;
    sortedSectors.forEach(([slug, items], sIdx) => {
      const ang = (sIdx / Math.max(1, sortedSectors.length)) * Math.PI * 2 - Math.PI / 2;
      const cx = Math.cos(ang) * outerRadius;
      const cy = Math.sin(ang) * outerRadius;
      items.sort((a, b) => b.degree - a.degree);
      const clusterR = clamp(72 + Math.sqrt(items.length) * 34, 88, 195);
      items.forEach((n, idx) => {
        if (idx === 0) {
          sectorPos.set(n.id, { x: cx, y: cy });
        } else {
          const a2 = ((idx - 1) / Math.max(1, items.length - 1)) * Math.PI * 2;
          const r2 = clusterR * (idx < 7 ? 0.56 : 0.9);
          sectorPos.set(n.id, { x: cx + Math.cos(a2) * r2, y: cy + Math.sin(a2) * r2 });
        }
      });
      const recTotal = items.reduce((acc, it) => acc + it.record_count, 0);
      sectorHalos.push({
        slug,
        label: items[0]?.sector_label || slug,
        cx,
        cy,
        radius: clusterR + 36,
        color: SECTOR_COLORS[slug] || '#60A5FA',
        count: recTotal,
      });
    });
  }

  // 3. Radial Influence Radar Layout (Markaz — Concentric influence rings!)
  const orbitPos = new Map<string, { x: number; y: number }>();
  const orbitRingRadii = [165, 345, 540, 740];
  {
    const ranked = [...nodes].sort((a, b) => b.degree - a.degree || b.record_count - a.record_count);
    const buckets: SimNode[][] = [[], [], [], []];
    ranked.forEach((n, idx) => {
      if (idx < 8) buckets[0].push(n);
      else if (idx < 26) buckets[1].push(n);
      else if (idx < 64) buckets[2].push(n);
      else buckets[3].push(n);
    });
    buckets.forEach((bucket, rIdx) => {
      const rad = orbitRingRadii[rIdx];
      bucket.forEach((n, i) => {
        const ang = (i / Math.max(1, bucket.length)) * Math.PI * 2 - Math.PI / 2 + rIdx * 0.25;
        orbitPos.set(n.id, { x: Math.cos(ang) * rad, y: Math.sin(ang) * rad });
      });
    });
  }

  let layoutMode: LayoutMode = 'constellation';
  const applyLayoutTargets = (mode: LayoutMode, immediate = false) => {
    layoutMode = mode;
    const srcMap = mode === 'sectors' ? sectorPos : mode === 'orbit' ? orbitPos : constellationPos;
    for (const n of nodes) {
      const pt = srcMap.get(n.id);
      if (!pt) continue;
      n.tx = pt.x;
      n.ty = pt.y;
      if (immediate) {
        n.x = pt.x;
        n.y = pt.y;
      }
    }
    root.querySelectorAll<HTMLButtonElement>('[data-map-mode]').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.mapMode === mode));
    });
  };
  applyLayoutTargets('constellation', reducedMotion);

  // Camera state
  let W = 0;
  let H = 0;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let camX = 0;
  let camY = 0;
  let zoom = 0.72;
  let targetCamX = 0;
  let targetCamY = 0;
  let targetZoom = 0.72;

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
  const emptyNotice = root.querySelector<HTMLElement>('.map-empty-notice');
  const visibleNodesEl = root.querySelector<HTMLElement>('[data-visible-nodes]');
  const visibleRecordsEl = root.querySelector<HTMLElement>('[data-visible-records]');

  // Bottom dock popovers & trays
  const sectorToggleBtn = root.querySelector<HTMLButtonElement>('[data-map-sector-toggle]');
  const sectorLabelEl = root.querySelector<HTMLElement>('[data-map-sector-label]');
  const sectorPopover = root.querySelector<HTMLElement>('[data-map-sector-popover]');
  const timelineToggleBtn = root.querySelector<HTMLButtonElement>('[data-map-timeline-toggle]');
  const timelineTray = root.querySelector<HTMLElement>('[data-map-timeline-tray]');
  const playBtn = root.querySelector<HTMLButtonElement>('[data-map-play]');
  const scrubber = root.querySelector<HTMLInputElement>('[data-map-scrubber]');
  const timeReadout = root.querySelector<HTMLElement>('[data-map-time-readout]');
  const allTimeBtn = root.querySelector<HTMLButtonElement>('[data-map-all-time]');

  // Story toast & auto-tour
  const storyToast = root.querySelector<HTMLElement>('[data-map-story-toast]');
  const storyText = root.querySelector<HTMLElement>('[data-map-story-text]');
  const storyOpenBtn = root.querySelector<HTMLButtonElement>('[data-map-story-open]');
  const tourBtn = root.querySelector<HTMLButtonElement>('[data-map-tour]');

  // Path finder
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
  const shockwaves: Shockwave[] = [];

  // Timeline state
  const months = graph.months || [];
  let timelineIdx = -1;
  let isPlaying = false;
  let playTimer = 0;

  // Guided Tour state
  let tourActive = false;
  let tourIndex = 0;
  let tourTimer = 0;
  let tourFocusNode: SimNode | null = null;
  const tourStops: SimNode[] = [
    ...nodes.filter(n => n.is_wave_brand).sort((a, b) => b.counterpart_count - a.counterpart_count).slice(0, 4),
    ...nodes.filter(n => n.own_count > 0 && n.kind !== 'creator').slice(0, 1),
    ...nodes.filter(n => n.kind === 'creator').sort((a, b) => b.record_count - a.record_count).slice(0, 2),
  ].filter((n, idx, arr) => arr.findIndex(x => x.id === n.id) === idx);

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

  const spawnShockwave = (x: number, y: number, color = '#60A5FA', maxR = 110) => {
    if (reducedMotion) return;
    shockwaves.push({ x, y, r: 10, maxR, alpha: 0.72, color });
  };

  const showToast = (message: string, nodeForButton: SimNode | null = null) => {
    if (!storyToast || !storyText) return;
    storyText.textContent = message;
    if (storyOpenBtn) {
      storyOpenBtn.hidden = !nodeForButton;
      storyOpenBtn.dataset.tourNodeId = nodeForButton?.id ?? '';
    }
    storyToast.hidden = false;
  };
  const hideToast = () => {
    if (storyToast) storyToast.hidden = true;
  };

  const stopTour = () => {
    if (!tourActive) return;
    tourActive = false;
    tourFocusNode = null;
    if (tourTimer) window.clearInterval(tourTimer);
    tourTimer = 0;
    if (tourBtn) {
      tourBtn.setAttribute('aria-pressed', 'false');
      tourBtn.textContent = tourBtn.dataset.startLabel ?? '✦ Tour';
    }
    if (!isPlaying) hideToast();
  };

  const fitNodes = (subset: SimNode[], immediate = false, maxZ = 1.4, useTargets = true) => {
    const list = subset.filter(n => n.visible);
    if (!list.length) return;
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const n of list) {
      const nx = useTargets ? n.tx : n.x;
      const ny = useTargets ? n.ty : n.y;
      minX = Math.min(minX, nx - n.r - 48);
      maxX = Math.max(maxX, nx + n.r + 48);
      minY = Math.min(minY, ny - n.r - 48);
      maxY = Math.max(maxY, ny + n.r + 48);
    }
    const bw = Math.max(180, maxX - minX);
    const bh = Math.max(180, maxY - minY);
    const padX = root.classList.contains('has-selection') && W > 960 ? 460 : 140;
    const availW = Math.max(260, W - padX);
    const availH = Math.max(260, H - 220);
    targetZoom = clamp(Math.min(availW / bw, availH / bh), 0.34, maxZ);
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    const drawerShift = root.classList.contains('has-selection') && W > 960 ? 195 / targetZoom : 0;
    targetCamX = cx + drawerShift;
    targetCamY = cy + 12 / targetZoom;
    if (immediate) {
      camX = targetCamX;
      camY = targetCamY;
      zoom = targetZoom;
    }
  };

  const focusCoreHubs = (immediate = false) => {
    if (layoutMode === 'sectors' || layoutMode === 'orbit') {
      fitNodes(nodes, immediate, 0.72, true);
      return;
    }
    const hubs = nodes.filter(n => n.visible && (n.degree >= 3 || n.is_wave_brand));
    if (hubs.length >= 4) fitNodes(hubs, immediate, 0.92, true);
    else fitNodes(nodes, immediate, 1.05, true);
  };

  const applyFilters = () => {
    const cutoffMonth = timelineIdx >= 0 && timelineIdx < months.length ? months[timelineIdx] : '';
    const prevVisible = new Set(nodes.filter(n => n.visible).map(n => n.id));
    visibleRecordIds = new Set();
    const activeMonthBrands = new Set<string>();
    let monthAdded = 0;

    for (const e of edges) {
      const matching = e.records.filter(r => {
        if (sector && (r.sector || e.sector) !== sector) return false;
        if (focusNodeId && e.source !== focusNodeId && e.target !== focusNodeId) return false;
        if (lens === 'own' && !e.is_own) return false;
        if (lens === 'promos' && !r.promo_code) return false;
        if (lens === 'disclosed' && !r.has_disclosure) return false;
        if (lens === 'waves' && !e.dst.is_wave_brand && !e.src.is_wave_brand) return false;
        if (cutoffMonth && (!r.month || r.month > cutoffMonth)) return false;
        return true;
      });
      e.visibleCount = matching.length;
      e.visible = matching.length > 0;
      const monthHits = cutoffMonth ? matching.filter(r => r.month === cutoffMonth) : [];
      e.isNewThisMonth = monthHits.length > 0;
      if (e.isNewThisMonth) {
        monthAdded += monthHits.length;
        activeMonthBrands.add(e.dst.label);
      }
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
        if (cutoffMonth && !prevVisible.has(n.id)) {
          n.bloom = 1;
          spawnShockwave(n.x, n.y, brandCoreColor(n), n.r * 3.8);
        }
      }
    }

    if (cutoffMonth && isPlaying) {
      const names = Array.from(activeMonthBrands).slice(0, 3).join(', ');
      const suffix = monthAdded > 0 ? ` · +${monthAdded}${names ? ' · ' + names : ''}` : '';
      showToast(`${cutoffMonth}${suffix}`);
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

  // Guided Auto-Pilot Spotlight Tour
  const visitTourStop = (idx: number) => {
    if (!tourStops.length) return;
    const stop = tourStops[idx % tourStops.length];
    if (!stop.visible) return;
    tourFocusNode = stop;
    spawnShockwave(stop.x, stop.y, brandCoreColor(stop), stop.r * 4.2);
    const cluster = [stop, ...(adj.get(stop.id) ?? []).filter(x => x.edge.visible).map(x => nodeById.get(x.neighbor)!)].filter(Boolean);
    fitNodes(cluster, false, 1.28, false);
    const detail = `${stop.label} · ${stop.counterpart_count} ↔ ${stop.record_count}${stop.sector_label ? ' · ' + stop.sector_label : ''}`;
    showToast(detail, stop);
  };

  const startTour = () => {
    if (!tourStops.length) return;
    stopPlayback();
    clearPath(true);
    select('', false);
    lens = 'all';
    sector = '';
    focusNodeId = '';
    applyFilters();
    tourActive = true;
    tourIndex = 0;
    if (tourBtn) {
      tourBtn.setAttribute('aria-pressed', 'true');
      tourBtn.textContent = tourBtn.dataset.stopLabel ?? '■ Stop';
    }
    visitTourStop(0);
    tourTimer = window.setInterval(() => {
      tourIndex = (tourIndex + 1) % tourStops.length;
      visitTourStop(tourIndex);
    }, 4400);
  };

  tourBtn?.addEventListener('click', () => {
    if (tourActive) stopTour();
    else startTour();
  });

  storyOpenBtn?.addEventListener('click', () => {
    const nid = storyOpenBtn.dataset.tourNodeId;
    if (!nid) return;
    stopTour();
    select(`node=${nid}`);
  });

  // BFS Shortest Path Finder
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
        spawnShockwave(node.x, node.y, '#FACC15', node.r * 3.5);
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
    fitNodes(pathSequence, false, 1.35, false);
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
          spawnShockwave(node.x, node.y, brandCoreColor(node), node.r * 4);
          const cluster = [node, ...(adj.get(nid) ?? []).filter(x => x.edge.visible).map(x => nodeById.get(x.neighbor)!)].filter(Boolean);
          fitNodes(cluster, false, 1.32, false);
        }
      } else if (selectedKey.startsWith('connection=') || selectedKey.startsWith('record=')) {
        const eid = selectedKey.startsWith('record=')
          ? recordEdges.get(selectedKey.slice('record='.length)) ?? ''
          : selectedKey.slice('connection='.length);
        const edge = edges.find(e => e.id === eid);
        if (edge) fitNodes([edge.src, edge.dst], false, 1.38, false);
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
    if (!tourActive) hideToast();
  };

  const startPlayback = () => {
    if (!months.length) return;
    stopTour();
    if (timelineTray) timelineTray.hidden = false;
    if (timelineToggleBtn) timelineToggleBtn.setAttribute('aria-pressed', 'true');
    isPlaying = true;
    if (playBtn) {
      playBtn.setAttribute('aria-pressed', 'true');
      playBtn.textContent = '❚❚';
    }
    if (timelineIdx < 0 || timelineIdx >= months.length - 1) {
      setTimelineIndex(Math.max(0, months.length - 20));
    }
    fitNodes(nodes, false, 0.85, false);
    playTimer = window.setInterval(() => {
      if (timelineIdx >= months.length - 1) {
        stopPlayback();
        return;
      }
      setTimelineIndex(timelineIdx + 1);
    }, 640);
  };

  timelineToggleBtn?.addEventListener('click', () => {
    if (!timelineTray) return;
    const willOpen = timelineTray.hidden;
    timelineTray.hidden = !willOpen;
    timelineToggleBtn.setAttribute('aria-pressed', String(willOpen));
    if (sectorPopover) {
      sectorPopover.hidden = true;
      sectorToggleBtn?.setAttribute('aria-expanded', 'false');
    }
    if (!willOpen) stopPlayback();
  });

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

  // Custom Borderless Sector Popover
  sectorToggleBtn?.addEventListener('click', () => {
    if (!sectorPopover) return;
    const willOpen = sectorPopover.hidden;
    sectorPopover.hidden = !willOpen;
    sectorToggleBtn.setAttribute('aria-expanded', String(willOpen));
    if (willOpen && timelineTray) {
      timelineTray.hidden = true;
      timelineToggleBtn?.setAttribute('aria-pressed', 'false');
    }
  });

  sectorPopover?.querySelectorAll<HTMLButtonElement>('[data-map-sector-val]').forEach(btn => {
    btn.addEventListener('click', () => {
      stopTour();
      sector = btn.dataset.mapSectorVal ?? '';
      sectorPopover.querySelectorAll<HTMLButtonElement>('[data-map-sector-val]').forEach(b =>
        b.setAttribute('aria-pressed', String(b.dataset.mapSectorVal === sector)),
      );
      if (sectorLabelEl) {
        sectorLabelEl.textContent = sector
          ? (btn.querySelector('span')?.textContent ?? sector)
          : (sectorToggleBtn?.dataset.defaultLabel ?? 'Sector');
      }
      sectorPopover.hidden = true;
      sectorToggleBtn?.setAttribute('aria-expanded', 'false');
      focusNodeId = '';
      select('', false);
      applyFilters();
      fitNodes(nodes, false, 1.25, false);
    });
  });

  // Layout Morph Switcher (Tarmoq / Sohalar / Markaz)
  root.querySelectorAll<HTMLButtonElement>('[data-map-mode]').forEach(btn => {
    btn.addEventListener('click', () => {
      stopTour();
      const mode = (btn.dataset.mapMode as LayoutMode) || 'constellation';
      applyLayoutTargets(mode, false);
      focusCoreHubs(false);
    });
  });

  // Path finder toggle
  pathBtn?.addEventListener('click', () => {
    stopTour();
    pathMode = !pathMode;
    clearPath(false);
    pathBtn.setAttribute('aria-pressed', String(pathMode));
    if (pathBanner) pathBanner.hidden = !pathMode;
    if (pathMode && pathStatus) pathStatus.textContent = pathBanner?.dataset.pickALabel ?? '';
  });
  pathClearBtn?.addEventListener('click', () => clearPath(true));

  // Story Lenses
  root.querySelectorAll<HTMLButtonElement>('[data-map-lens]').forEach(btn => {
    btn.addEventListener('click', () => {
      stopTour();
      lens = btn.dataset.mapLens ?? 'all';
      focusNodeId = '';
      clearPath(true);
      select('', false);
      trackEvent({ event_type: 'filter_apply', metadata: { lens } });
      applyFilters();
      if (lens === 'all') focusCoreHubs(false);
      else fitNodes(nodes, false, 1.32, false);
    });
  });

  // Zoom controls
  root.querySelectorAll<HTMLButtonElement>('[data-map-zoom]').forEach(btn => {
    btn.addEventListener('click', () => {
      stopTour();
      const action = btn.dataset.mapZoom;
      if (action === 'fit') {
        focusNodeId = '';
        applyFilters();
        fitNodes(nodes, false, 1.0, false);
      } else if (action === 'in') {
        targetZoom = clamp(targetZoom * 1.35, 0.25, 3.4);
      } else if (action === 'out') {
        targetZoom = clamp(targetZoom * 0.74, 0.25, 3.4);
      }
    });
  });

  // Search combobox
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

  document.addEventListener('click', event => {
    if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    // Close sector popover on outside click
    if (sectorPopover && !sectorPopover.hidden && !sectorPopover.contains(event.target) && !sectorToggleBtn?.contains(event.target)) {
      sectorPopover.hidden = true;
      sectorToggleBtn?.setAttribute('aria-expanded', 'false');
    }
    const focusBtn = event.target.closest<HTMLButtonElement>('[data-map-focus]');
    if (focusBtn) {
      stopTour();
      const nid = focusBtn.dataset.mapFocus ?? '';
      focusNodeId = focusNodeId === nid ? '' : nid;
      applyFilters();
      fitNodes(nodes, false, 1.32, false);
      return;
    }
    const pathFromBtn = event.target.closest<HTMLButtonElement>('[data-map-path-from]');
    if (pathFromBtn) {
      stopTour();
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
    stopTour();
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

  const edgeControlPoint = (e: SimEdge, ax: number, ay: number, bx: number, by: number) => {
    const mx = (ax + bx) / 2;
    const my = (ay + by) / 2;
    const dx = bx - ax;
    const dy = by - ay;
    const len = Math.hypot(dx, dy) || 1;
    const offset = Math.min(len * e.curveAmt, 68) * e.curveSign;
    return { cx: mx - (dy / len) * offset, cy: my + (dx / len) * offset };
  };

  const pickEdge = (sx: number, sy: number): SimEdge | null => {
    const w = screenToWorld(sx, sy);
    const thresh = 9 / zoom;
    let best: SimEdge | null = null;
    let bestDist = thresh;
    for (const e of edges) {
      if (!e.visible) continue;
      const { cx, cy } = edgeControlPoint(e, e.src.x, e.src.y, e.dst.x, e.dst.y);
      for (const sample of [0.25, 0.5, 0.75]) {
        const pt = quadPoint(e.src.x, e.src.y, cx, cy, e.dst.x, e.dst.y, sample);
        const d = Math.hypot(w.x - pt.x, w.y - pt.y);
        if (d < bestDist) {
          bestDist = d;
          best = e;
        }
      }
    }
    return best;
  };

  // Pointer & wheel interaction
  canvas.addEventListener('pointerdown', event => {
    stopTour();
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
      draggingNode.tx = w.x;
      draggingNode.ty = w.y;
      // Elastic spring pull on immediate neighbors!
      for (const { neighbor, edge } of adj.get(draggingNode.id) ?? []) {
        if (!edge.visible) continue;
        const nb = nodeById.get(neighbor);
        if (nb) {
          nb.vx += dx * 0.1;
          nb.vy += dy * 0.1;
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

    if (wasDragging && pointerMoved) {
      spawnShockwave(wasDragging.x, wasDragging.y, brandCoreColor(wasDragging), wasDragging.r * 3.2);
      return;
    }

    if (!pointerMoved) {
      const hitNode = wasDragging ?? pickNode(sx, sy);
      if (hitNode) {
        if (pathMode) {
          if (!pathStartId) {
            pathStartId = hitNode.id;
            spawnShockwave(hitNode.x, hitNode.y, '#FACC15', hitNode.r * 3.2);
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
      stopTour();
      const rect = canvas.getBoundingClientRect();
      const sx = event.clientX - rect.left;
      const sy = event.clientY - rect.top;
      const before = screenToWorld(sx, sy);
      const factor = Math.exp(-event.deltaY * 0.0014);
      targetZoom = clamp(targetZoom * factor, 0.24, 3.6);
      zoom = zoom + (targetZoom - zoom) * 0.55;
      const after = screenToWorld(sx, sy);
      camX += before.x - after.x;
      camY += before.y - after.y;
      targetCamX = camX;
      targetCamY = camY;
    },
    { passive: false },
  );

  // Determine active spotlight set
  const getSpotlight = () => {
    if (pathNodeIds.size > 0) {
      return { active: true, nodes: pathNodeIds, edges: pathEdgeIds, isPath: true };
    }
    const focalNode =
      hoveredNode ??
      tourFocusNode ??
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

  // === Main 60fps Cinematic Render Loop ===
  let tickTime = 0;
  const render = () => {
    tickTime += reducedMotion ? 0 : 0.015;

    // Smooth camera & node layout morphing
    camX += (targetCamX - camX) * 0.11;
    camY += (targetCamY - camY) * 0.11;
    zoom += (targetZoom - zoom) * 0.12;

    for (const n of nodes) {
      if (n !== draggingNode) {
        n.x += (n.tx - n.x) * 0.095 + n.vx;
        n.y += (n.ty - n.y) * 0.095 + n.vy;
        n.vx *= 0.86;
        n.vy *= 0.86;
        // Keep dragged neighbor drift persistent only subtly
        if (Math.abs(n.vx) > 0.05 || Math.abs(n.vy) > 0.05) {
          n.tx += n.vx * 0.18;
          n.ty += n.vy * 0.18;
        }
      }
      if (n.bloom > 0.01) n.bloom *= 0.94;
      else n.bloom = 0;
    }

    ctx.clearRect(0, 0, W, H);

    // 1. Subtle Parallax Deep-Space Starfield
    ctx.save();
    for (const s of stars) {
      const sx = ((s.x - camX * 0.18) % (W + 200) + W + 200) % (W + 200) - 100;
      const sy = ((s.y - camY * 0.18) % (H + 200) + H + 200) % (H + 200) - 100;
      const twinkle = reducedMotion ? 1 : 0.72 + Math.sin(tickTime * 1.4 + s.twinkle) * 0.28;
      ctx.fillStyle = `rgba(186, 214, 255, ${s.a * twinkle})`;
      ctx.beginPath();
      ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    const spot = getSpotlight();

    // 2. Mode-Specific Spatial Guides (Industry Galaxy Halos / Concentric Radar Rings)
    if (layoutMode === 'sectors') {
      ctx.save();
      for (const h of sectorHalos) {
        if (sector && h.slug !== sector) continue;
        const p = worldToScreen(h.cx, h.cy);
        const rad = h.radius * zoom;
        if (p.x + rad < 0 || p.x - rad > W || p.y + rad < 0 || p.y - rad > H) continue;
        const grad = ctx.createRadialGradient(p.x, p.y, rad * 0.15, p.x, p.y, rad);
        grad.addColorStop(0, `${h.color}16`);
        grad.addColorStop(0.8, `${h.color}09`);
        grad.addColorStop(1, `${h.color}00`);
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = `${h.color}30`;
        ctx.lineWidth = 1.2;
        ctx.setLineDash([4, 6]);
        ctx.beginPath();
        ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.font = '700 12px "Unbounded Variable", "Onest Variable", sans-serif';
        ctx.fillStyle = 'rgba(241, 245, 249, 0.78)';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        ctx.fillText(`${h.label} · ${h.count}`, p.x, p.y - rad - 8);
      }
      ctx.restore();
    } else if (layoutMode === 'orbit') {
      ctx.save();
      const center = worldToScreen(0, 0);
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.1)';
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 7]);
      for (const rad of orbitRingRadii) {
        ctx.beginPath();
        ctx.arc(center.x, center.y, rad * zoom, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.restore();
    }

    // 3. Soft Ambient Nebula Glow Behind Major Brand Hubs
    for (const n of nodes) {
      if (!n.visible || n.degree < 3 || n.kind === 'creator') continue;
      if (spot.active && !spot.nodes.has(n.id)) continue;
      const driftX = reducedMotion ? 0 : Math.sin(tickTime + n.phase) * 2.5;
      const driftY = reducedMotion ? 0 : Math.cos(tickTime * 0.82 + n.phase) * 2.5;
      const p = worldToScreen(n.x + driftX, n.y + driftY);
      const rad = n.r * zoom * 3.4;
      if (p.x + rad < 0 || p.x - rad > W || p.y + rad < 0 || p.y - rad > H) continue;
      const col = brandCoreColor(n);
      const grad = ctx.createRadialGradient(p.x, p.y, 2, p.x, p.y, rad);
      grad.addColorStop(0, `${col}38`);
      grad.addColorStop(0.5, `${col}12`);
      grad.addColorStop(1, `${col}00`);
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
      ctx.fill();
    }

    // 4. Curved Quadratic Bezier Signal Arcs + Multi-Segment Luminous Comet Trails
    edges.forEach((e, idx) => {
      if (!e.visible) return;
      const isLit = !spot.active || spot.edges.has(e.id);
      const isPathEdge = spot.isPath && spot.edges.has(e.id);
      const sDx = reducedMotion ? 0 : Math.sin(tickTime + e.src.phase) * 2.5;
      const sDy = reducedMotion ? 0 : Math.cos(tickTime * 0.82 + e.src.phase) * 2.5;
      const dDx = reducedMotion ? 0 : Math.sin(tickTime + e.dst.phase) * 2.5;
      const dDy = reducedMotion ? 0 : Math.cos(tickTime * 0.82 + e.dst.phase) * 2.5;
      const a = worldToScreen(e.src.x + sDx, e.src.y + sDy);
      const b = worldToScreen(e.dst.x + dDx, e.dst.y + dDy);
      const { cx, cy } = edgeControlPoint(e, a.x, a.y, b.x, b.y);

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo(cx, cy, b.x, b.y);
      const col = isPathEdge ? '#FACC15' : edgeColor(e);
      ctx.strokeStyle = col;
      ctx.globalAlpha = isPathEdge ? 0.96 : isLit ? (e.isNewThisMonth ? 0.88 : spot.active ? 0.65 : 0.28) : 0.045;
      ctx.lineWidth = isPathEdge ? 3.2 : e.isNewThisMonth ? 2.4 : clamp(1.0 + Math.log2(e.visibleCount + 1) * 0.55, 1, 2.8);
      ctx.stroke();

      // Multi-segment luminous comet tail gliding along the Bezier arc!
      if (!reducedMotion && isLit && (spot.active || e.visibleCount >= 2 || e.is_own || e.isNewThisMonth || idx % 3 === 0)) {
        const speed = isPathEdge ? 0.65 : spot.active ? 0.48 : 0.28;
        const headT = e.is_own ? (Math.sin(tickTime * 1.7 + idx) + 1) / 2 : (tickTime * speed + idx * 0.17) % 1;
        const cometColor = isPathEdge ? '#FEF08A' : e.is_own ? '#FCD34D' : e.has_disclosure ? '#6EE7B7' : '#93C5FD';
        for (let seg = 4; seg >= 0; seg--) {
          const tSeg = clamp(headT - seg * 0.022, 0, 1);
          const pt = quadPoint(a.x, a.y, cx, cy, b.x, b.y, tSeg);
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, (isPathEdge ? 3.8 : 2.6) * (1 - seg * 0.16), 0, Math.PI * 2);
          ctx.fillStyle = cometColor;
          ctx.globalAlpha = (1 - seg * 0.2) * (isPathEdge ? 1 : 0.9);
          ctx.fill();
        }
      }
      ctx.restore();
    });

    // 5. Interactive Click / Drop Shockwaves
    for (let i = shockwaves.length - 1; i >= 0; i--) {
      const sw = shockwaves[i];
      sw.r += (sw.maxR - sw.r) * 0.11 + 1.4;
      sw.alpha *= 0.92;
      if (sw.alpha < 0.02) {
        shockwaves.splice(i, 1);
        continue;
      }
      const p = worldToScreen(sw.x, sw.y);
      ctx.save();
      ctx.beginPath();
      ctx.arc(p.x, p.y, sw.r * zoom, 0, Math.PI * 2);
      ctx.strokeStyle = sw.color;
      ctx.globalAlpha = sw.alpha;
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.restore();
    }

    // 6. Precision Multi-Layered Nodes (Collect label candidates for zero-overlap pass!)
    type LabelCandidate = { node: SimNode; sx: number; sy: number; sr: number; priority: number; focused: boolean };
    const labelCandidates: LabelCandidate[] = [];

    for (const n of nodes) {
      if (!n.visible) continue;
      const isLit = !spot.active || spot.nodes.has(n.id);
      const isFocused =
        hoveredNode === n ||
        tourFocusNode === n ||
        selectedKey === `node=${n.id}` ||
        pathStartId === n.id ||
        pathEndId === n.id;
      const driftX = reducedMotion ? 0 : Math.sin(tickTime + n.phase) * 2.5;
      const driftY = reducedMotion ? 0 : Math.cos(tickTime * 0.82 + n.phase) * 2.5;
      const p = worldToScreen(n.x + driftX, n.y + driftY);
      const sr = n.r * zoom;
      if (p.x + sr + 140 < 0 || p.x - sr - 140 > W || p.y + sr + 70 < 0 || p.y - sr - 70 > H) continue;

      ctx.save();
      ctx.globalAlpha = isLit ? 1 : 0.1;

      // Timeline bloom ripple
      if (n.bloom > 0.02) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, sr + (1 - n.bloom) * 38, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(96, 165, 250, ${n.bloom * 0.8})`;
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      if (n.kind === 'creator') {
        // Creator: Precision obsidian glass ring with platform-tinted luminous rim
        const rimColor = (n.platform && PLATFORM_COLORS[n.platform]) || '#E2E8F0';
        if (isFocused) {
          ctx.beginPath();
          ctx.arc(p.x, p.y, sr + 7, 0, Math.PI * 2);
          ctx.fillStyle = `${rimColor}28`;
          ctx.fill();
        }
        ctx.beginPath();
        ctx.arc(p.x, p.y, sr, 0, Math.PI * 2);
        ctx.fillStyle = '#131926';
        ctx.fill();
        ctx.lineWidth = isFocused ? 3 : 2.1;
        ctx.strokeStyle = isFocused ? '#FFFFFF' : rimColor;
        ctx.stroke();

        if (sr >= 10) {
          ctx.font = `700 ${Math.round(clamp(sr * 0.62, 8, 13))}px "Onest Variable", sans-serif`;
          ctx.fillStyle = '#F8FAFC';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(n.initials, p.x, p.y + 0.5);
        }
      } else {
        // Brand / Entity: Radial-lit sphere + outer emerald disclosure arc gauge!
        const col = brandCoreColor(n);
        if (isFocused || n.is_wave_brand || n.own_count > 0 || n.high_risk) {
          const pulse = reducedMotion ? 0 : Math.sin(tickTime * 2 + n.phase) * 2.2;
          ctx.beginPath();
          ctx.arc(p.x, p.y, sr + (isFocused ? 8 : 5) + pulse, 0, Math.PI * 2);
          ctx.fillStyle = `${col}26`;
          ctx.fill();
        }
        const sph = ctx.createRadialGradient(p.x - sr * 0.3, p.y - sr * 0.3, sr * 0.1, p.x, p.y, sr);
        sph.addColorStop(0, '#FFFFFF55');
        sph.addColorStop(0.35, col);
        sph.addColorStop(1, col);
        ctx.beginPath();
        ctx.arc(p.x, p.y, sr, 0, Math.PI * 2);
        ctx.fillStyle = col;
        ctx.fill();
        ctx.fillStyle = sph;
        ctx.fill();

        // Outer emerald arc gauge showing explicit ad disclosure % right on the node!
        if (n.disclosed_count > 0 && n.record_count > 0 && sr >= 10) {
          const ratio = clamp(n.disclosed_count / n.record_count, 0.08, 1);
          ctx.beginPath();
          ctx.arc(p.x, p.y, sr + 3.2, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * ratio);
          ctx.strokeStyle = '#34D399';
          ctx.lineWidth = 2.4;
          ctx.lineCap = 'round';
          ctx.stroke();
        }

        if (sr >= 11) {
          ctx.font = `700 ${Math.round(clamp(sr * 0.58, 8, 14))}px "Onest Variable", sans-serif`;
          ctx.fillStyle = '#FFFFFF';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(n.initials, p.x, p.y + 0.5);
        }
      }
      ctx.restore();

      // Queue candidate for collision-free label pass
      if (isLit) {
        const eligible =
          isFocused ||
          (spot.active && spot.nodes.has(n.id)) ||
          n.degree >= 5 ||
          (n.is_wave_brand && n.counterpart_count >= 2) ||
          (zoom >= 0.85 && n.degree >= 2) ||
          zoom >= 1.25;
        if (eligible) {
          const priority =
            (isFocused ? 1000 : 0) +
            (spot.active && spot.nodes.has(n.id) ? 500 : 0) +
            (n.is_wave_brand ? 120 : 0) +
            n.degree * 10 +
            n.record_count;
          labelCandidates.push({ node: n, sx: p.x, sy: p.y, sr, priority, focused: isFocused });
        }
      }
    }

    // 7. Guaranteed Zero-Overlap 2D Label Engine (highest-priority labels placed first!)
    labelCandidates.sort((a, b) => b.priority - a.priority);
    const placedBoxes: Array<[number, number, number, number]> = [];
    for (const cand of labelCandidates) {
      const fontSize = cand.focused || cand.node.degree >= 6 ? 12.5 : 11.5;
      ctx.font = `${cand.focused || cand.node.degree >= 4 ? 700 : 500} ${fontSize}px "Onest Variable", sans-serif`;
      const tw = ctx.measureText(cand.node.label).width;
      const bw = tw + 14;
      const bh = fontSize + 7;
      const bx1 = cand.sx - bw / 2;
      const by1 = cand.sy + cand.sr + 6;
      const bx2 = bx1 + bw;
      const by2 = by1 + bh;

      // Skip if overlapping any higher-priority label (unless focused!)
      if (!cand.focused) {
        let collides = false;
        for (const [ox1, oy1, ox2, oy2] of placedBoxes) {
          if (bx1 < ox2 + 4 && bx2 > ox1 - 4 && by1 < oy2 + 3 && by2 > oy1 - 3) {
            collides = true;
            break;
          }
        }
        if (collides) continue;
      }
      placedBoxes.push([bx1, by1, bx2, by2]);

      ctx.save();
      ctx.fillStyle = cand.focused ? 'rgba(28, 78, 216, 0.92)' : 'rgba(9, 13, 22, 0.8)';
      drawRoundedRect(ctx, bx1, by1, bw, bh, 7);
      ctx.fill();
      ctx.fillStyle = '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillText(cand.node.label, cand.sx, by1 + 3);
      ctx.restore();
    }

    // 8. Crisp Canvas-Drawn Floating Hover Preview Card (100% CSP-safe!)
    if (hoveredNode && !draggingNode && !isPanning) {
      const cardW = 248;
      const cardH = 84;
      let cx = pointerScreenX + 20;
      let cy = pointerScreenY - cardH / 2;
      if (cx + cardW > W - 20) cx = pointerScreenX - cardW - 20;
      cy = clamp(cy, 88, H - cardH - 104);

      ctx.save();
      ctx.fillStyle = 'rgba(13, 18, 29, 0.96)';
      drawRoundedRect(ctx, cx, cy, cardW, cardH, 16);
      ctx.fill();

      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.font = '700 11px "Onest Variable", sans-serif';
      ctx.fillStyle = hoveredNode.own_count > 0 ? '#FBBF24' : '#93C5FD';
      const kicker = hoveredNode.sector_label || hoveredNode.kind_label;
      ctx.fillText(kicker.slice(0, 32), cx + 15, cy + 13);

      ctx.font = '700 14.5px "Unbounded Variable", "Onest Variable", sans-serif';
      ctx.fillStyle = '#FFFFFF';
      ctx.fillText(hoveredNode.label.slice(0, 21), cx + 15, cy + 30);

      ctx.font = '500 12px "Onest Variable", sans-serif';
      ctx.fillStyle = 'rgba(226, 232, 240, 0.78)';
      const line = `${hoveredNode.record_count} · ${hoveredNode.counterpart_count}${hoveredNode.year_span ? ' · ' + hoveredNode.year_span : ''}`;
      ctx.fillText(line, cx + 15, cy + 56);
      ctx.restore();
    }

    requestAnimationFrame(render);
  };

  // Read initial URL params (?lens=..., ?sector=..., ?mode=..., ?play=1, #node=...)
  const params = new URLSearchParams(location.search);
  const initLens = params.get('lens') ?? '';
  if (['all', 'waves', 'own', 'promos', 'disclosed'].includes(initLens)) lens = initLens;
  const initSector = params.get('sector') ?? '';
  if (initSector) {
    sector = initSector;
    const matchBtn = sectorPopover?.querySelector<HTMLButtonElement>(`[data-map-sector-val="${initSector}"]`);
    if (matchBtn && sectorLabelEl) {
      sectorLabelEl.textContent = matchBtn.querySelector('span')?.textContent ?? initSector;
      matchBtn.setAttribute('aria-pressed', 'true');
    }
  }
  const initMode = params.get('mode') as LayoutMode | null;
  if (initMode && ['constellation', 'sectors', 'orbit'].includes(initMode)) {
    applyLayoutTargets(initMode, reducedMotion);
  }

  applyFilters();
  if (lens === 'all' && !sector) focusCoreHubs(true);
  else fitNodes(nodes, true, 1.25, true);

  const initialHash = location.hash.slice(1);
  if (initialHash) showSelection(initialHash, true);

  if (params.get('play') === '1' && months.length) {
    startPlayback();
  }

  window.addEventListener('hashchange', () => showSelection(location.hash.slice(1), true));
  root.dataset.mapReady = 'true';
  requestAnimationFrame(render);
}
