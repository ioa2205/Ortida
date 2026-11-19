type EgoNode = {
  id: string;
  label: string;
  initials: string;
  kind: string;
  platform?: string;
  focus: boolean;
  url: string;
};
type EgoEdge = {
  id: string;
  source: string;
  target: string;
  kind: string;
  is_own?: boolean;
  has_disclosure?: boolean;
  count?: number;
  label: string;
  url: string;
};

type PlacedNode = EgoNode & { x: number; y: number; r: number; phase: number };

export async function mountEgoMap(container: HTMLElement) {
  const scriptId = container.dataset.egoMap;
  const raw = scriptId ? document.getElementById(scriptId)?.textContent : null;
  if (!raw) return;
  const data: { nodes: EgoNode[]; edges: EgoEdge[] } = JSON.parse(raw);
  if (!data.nodes.length) return;

  const canvas = document.createElement('canvas');
  canvas.className = 'ego-canvas';
  container.replaceChildren(canvas);
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let W = 0;
  let H = 0;
  let placed: PlacedNode[] = [];
  let hovered: PlacedNode | null = null;

  const layout = () => {
    const rect = container.getBoundingClientRect();
    W = Math.max(260, rect.width);
    H = Math.max(280, rect.height);
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const cx = W / 2;
    const cy = H / 2;
    const focus = data.nodes.find(n => n.focus) ?? data.nodes[0];
    const others = data.nodes.filter(n => n.id !== focus.id);
    const rx = Math.min(W * 0.36, 260);
    const ry = Math.min(H * 0.36, 128);

    placed = [
      { ...focus, x: cx, y: cy, r: 24, phase: 0 },
      ...others.map((n, i) => {
        const ang = (i / Math.max(1, others.length)) * Math.PI * 2 - Math.PI / 2;
        return {
          ...n,
          x: cx + Math.cos(ang) * rx,
          y: cy + Math.sin(ang) * ry,
          r: 15,
          phase: i * 0.7,
        };
      }),
    ];
  };

  layout();
  new ResizeObserver(layout).observe(container);

  const byId = () => new Map(placed.map(n => [n.id, n]));

  canvas.addEventListener('pointermove', event => {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    hovered = placed.find(n => Math.hypot(n.x - x, n.y - y) <= n.r + 10) ?? null;
    canvas.classList.toggle('is-hovering', Boolean(hovered));
  });

  canvas.addEventListener('pointerup', event => {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const hit = placed.find(n => Math.hypot(n.x - x, n.y - y) <= n.r + 10);
    if (hit && !hit.focus && hit.url) location.assign(hit.url);
  });

  let t = 0;
  const draw = () => {
    t += reducedMotion ? 0 : 0.018;
    ctx.clearRect(0, 0, W, H);
    const map = byId();

    // Edges + animated directional particles
    data.edges.forEach((e, i) => {
      const a = map.get(e.source);
      const b = map.get(e.target);
      if (!a || !b) return;
      const lit = !hovered || hovered.id === a.id || hovered.id === b.id;
      ctx.save();
      ctx.globalAlpha = lit ? 0.75 : 0.14;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = e.is_own ? '#F59E0B' : e.has_disclosure ? '#10B981' : '#60A5FA';
      ctx.lineWidth = e.is_own ? 2.4 : 1.7;
      ctx.stroke();

      if (!reducedMotion && lit) {
        const p = e.is_own ? (Math.sin(t * 2 + i) + 1) / 2 : (t * 0.45 + i * 0.19) % 1;
        ctx.beginPath();
        ctx.arc(a.x + (b.x - a.x) * p, a.y + (b.y - a.y) * p, 2.8, 0, Math.PI * 2);
        ctx.fillStyle = e.is_own ? '#FCD34D' : '#BFDBFE';
        ctx.fill();
      }
      ctx.restore();
    });

    // Nodes + labels
    for (const n of placed) {
      const lit = !hovered || hovered.id === n.id || n.focus;
      ctx.save();
      ctx.globalAlpha = lit ? 1 : 0.25;
      if (n.focus) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + 7 + (reducedMotion ? 0 : Math.sin(t * 2) * 2), 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(59, 130, 246, 0.24)';
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = n.focus ? '#1C4ED8' : n.kind === 'creator' ? '#FFFFFF' : '#60A5FA';
      ctx.fill();

      ctx.font = `700 ${n.focus ? 13 : 10}px "Onest Variable", sans-serif`;
      ctx.fillStyle = !n.focus && n.kind === 'creator' ? '#111318' : '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(n.initials, n.x, n.y + 0.5);

      ctx.font = `${n.focus ? 700 : 600} ${n.focus ? 13 : 11.5}px "Onest Variable", sans-serif`;
      ctx.fillStyle = '#F8FAFC';
      ctx.textBaseline = 'top';
      ctx.fillText(n.label, n.x, n.y + n.r + 6);
      ctx.restore();
    }

    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
}
