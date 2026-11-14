import type { Core, ElementDefinition, NodeSingular, StylesheetJson } from 'cytoscape';
import { trackEvent } from './analytics';

type MapNode = {
  id: string;
  label: string;
  kind: string;
  code?: string;
  degree: number;
  risk_level?: string;
  high_risk?: boolean;
  platform?: string;
  specialty?: string;
  year_span?: string;
};
type Observation = { id: string; date: string; url: string; lookup: string; high_risk?: boolean };
type MapEdge = {
  id: string;
  source: string;
  target: string;
  kind: string;
  kind_label?: string;
  high_risk?: boolean;
  records: Observation[];
};
type MapData = { nodes: MapNode[]; edges: MapEdge[] };

const nodeColors: Record<string, string> = {
  creator: '#00f0ff',
  brand: '#e2ff00',
  company: '#a3e635',
  organization: '#fbbf24',
  public_figure: '#c084fc',
  event: '#a855f7',
  media: '#fb923c',
  agency: '#818cf8',
  learning_center: '#38bdf8',
  it_course: '#10b981',
  educator: '#2dd4bf',
  promo_network: '#f59e0b',
  investigated: '#ff2a2a',
};

const edgeColors: Record<string, string> = {
  promotion: '#a3e635',
  campaign: '#e2ff00',
  collaboration: '#38bdf8',
  credit: '#fb923c',
  award: '#c084fc',
  contact: '#818cf8',
  founding: '#fbbf24',
  teaches_at: '#2dd4bf',
  instructs_course: '#10b981',
  offers_course: '#38bdf8',
  network_member: '#f59e0b',
  high_risk_promo: '#ff2a2a',
  affiliated_with: '#818cf8',
};

const styles: StylesheetJson = [
  {
    selector: 'node',
    style: {
      'background-color': 'data(color)',
      'background-opacity': 0.92,
      'border-width': 2.5,
      'border-color': '#05070d',
      'width': 'mapData(degree, 0, 14, 18, 52)',
      'height': 'mapData(degree, 0, 14, 18, 52)',
      'underlay-color': 'data(color)',
      'underlay-shape': 'ellipse',
      'underlay-opacity': 0.26,
      'underlay-padding': 8,
      'font-family': 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
      'font-size': 14,
      'font-weight': 700,
      'color': '#f8fafc',
      'text-margin-y': 9,
      'text-valign': 'bottom',
      'text-wrap': 'wrap',
      'text-max-width': '210px',
      'text-background-color': '#050811',
      'text-background-opacity': 0.92,
      'text-background-padding': '5px',
      'text-background-shape': 'roundrectangle',
      'text-outline-color': '#020306',
      'text-outline-width': 2.2,
      'min-zoomed-font-size': 0,
      'transition-property': 'border-width, underlay-opacity, underlay-padding, opacity',
      'transition-duration': 240,
    },
  },
  {
    selector: 'node[kind = "creator"]',
    style: {
      'background-color': '#05131c',
      'border-width': 3.4,
      'border-color': 'data(color)',
      'underlay-opacity': 0.24,
    },
  },
  {
    selector: 'node[kind = "educator"], node[kind = "public_figure"]',
    style: {
      'background-color': '#0b0918',
      'border-width': 3.4,
      'border-color': 'data(color)',
    },
  },
  { selector: 'node[kind = "media"]', style: { 'shape': 'diamond' } },
  {
    selector: 'node[kind = "learning_center"]',
    style: {
      'shape': 'round-rectangle',
      'border-width': 3,
      'border-color': '#ffffff',
      'underlay-opacity': 0.34,
    },
  },
  { selector: 'node[kind = "it_course"]', style: { 'shape': 'hexagon' } },
  {
    selector: 'node[kind = "promo_network"]',
    style: { 'shape': 'pentagon', 'border-width': 3, 'border-color': '#fde047' },
  },
  {
    selector: 'node[kind = "investigated"]',
    style: {
      'shape': 'ellipse',
      'background-color': '#ff2a2a',
      'border-width': 4.5,
      'border-color': '#ffffff',
      'underlay-color': '#ff2a2a',
      'underlay-opacity': 0.52,
      'underlay-padding': 14,
    },
  },
  {
    selector: 'node[?high_risk]',
    style: {
      'border-width': 3.8,
      'border-color': '#ff2a2a',
      'underlay-color': '#ff2a2a',
      'underlay-opacity': 0.44,
      'underlay-padding': 12,
    },
  },
  { selector: 'node[degree = 0]', style: { 'opacity': 0.42, 'underlay-opacity': 0 } },
  {
    selector: 'node.map-label, node.map-hover, node.map-selected, node.map-neighbor',
    style: { 'label': 'data(label)' },
  },
  {
    selector: 'node.map-neighbor',
    style: {
      'width': 26,
      'height': 26,
      'border-width': 3,
      'border-color': '#ffffff',
      'underlay-opacity': 0.42,
      'underlay-padding': 8,
      'color': '#ffffff',
      'text-margin-y': 7,
      'text-background-color': '#060a14',
      'text-background-opacity': 0.94,
      'text-background-padding': '4px',
      'z-index': 20,
    },
  },
  {
    selector: 'node.map-hover',
    style: {
      'underlay-opacity': 0.6,
      'underlay-padding': 14,
      'border-width': 4,
      'border-color': '#e2ff00',
      'color': '#e2ff00',
      'z-index': 28,
    },
  },
  {
    selector: 'node.map-selected',
    style: {
      'width': 44,
      'height': 44,
      'background-opacity': 1,
      'border-width': 4.5,
      'border-color': '#ffffff',
      'underlay-opacity': 0.65,
      'underlay-padding': 14,
      'color': '#e2ff00',
      'text-margin-y': 8,
      'text-background-color': '#03060d',
      'text-background-opacity': 0.97,
      'text-background-padding': '6px',
      'z-index': 35,
    },
  },
  {
    selector: 'edge',
    style: {
      'curve-style': 'bezier',
      'control-point-step-size': 42,
      'line-color': 'data(color)',
      'target-arrow-color': 'data(color)',
      'target-arrow-shape': 'triangle',
      'arrow-scale': 0.82,
      'width': 1.75,
      'opacity': 0.58,
      'font-family': 'SFMono-Regular, Consolas, Liberation Mono, monospace',
      'font-size': 10,
      'font-weight': 600,
      'color': '#f8fafc',
      'text-background-color': '#04060b',
      'text-background-opacity': 0.92,
      'text-background-padding': '3px',
      'text-background-shape': 'roundrectangle',
    },
  },
  {
    selector: 'edge[?high_risk]',
    style: {
      'line-color': '#ff2a2a',
      'target-arrow-color': '#ff2a2a',
      'width': 2.8,
      'opacity': 0.92,
      'line-style': 'solid',
    },
  },
  {
    selector: 'edge[visibleCount > 1]',
    style: {
      'label': 'data(visibleCount)',
      'font-size': 10.5,
      'color': '#e2ff00',
      'text-background-color': '#05070c',
      'text-background-opacity': 0.95,
      'text-background-padding': '3px',
    },
  },
  {
    selector: 'edge[kind = "award"], edge[kind = "affiliated_with"]',
    style: { 'line-style': 'dashed', 'line-dash-pattern': [5, 4] },
  },
  {
    selector: 'edge.map-connected-edge',
    style: {
      'width': 3,
      'opacity': 0.94,
      'z-index': 18,
    },
  },
  {
    selector: 'edge.map-hover, edge.map-selected',
    style: {
      'width': 3.8,
      'opacity': 1,
      'label': 'data(edgeBadge)',
      'font-family': 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
      'font-size': 13,
      'font-weight': 700,
      'color': '#e2ff00',
      'text-background-color': '#03060d',
      'text-background-opacity': 0.96,
      'text-background-padding': '5px',
      'z-index': 28,
    },
  },
  {
    selector: '.map-dim',
    style: {
      'opacity': 0.08,
      'underlay-opacity': 0,
    },
  },
  { selector: '.map-hidden', style: { 'display': 'none' } },
];

function computeEdgeBadge(kindLabel: string | undefined, kind: string, count: number): string {
  const base = (kindLabel || kind.replace(/_/g, ' ')).toUpperCase();
  return count > 1 ? `${base} · ×${count}` : base;
}

function elementsFor(graph: MapData): ElementDefinition[] {
  return [
    ...graph.nodes.map((node, index) => {
      const angle = index * Math.PI * (3 - Math.sqrt(5));
      const radius = 44 * Math.sqrt(index + 1);
      return {
        data: { ...node, color: nodeColors[node.kind] ?? '#e8c58b' },
        position: { x: radius * Math.cos(angle), y: radius * Math.sin(angle) },
      };
    }),
    ...graph.edges.map(edge => ({
      data: {
        ...edge,
        visibleCount: edge.records.length,
        edgeBadge: computeEdgeBadge(edge.kind_label, edge.kind, edge.records.length),
        color: edgeColors[edge.kind] ?? '#b9d77a',
      },
    })),
  ];
}

export async function mountCreatorMap(root: HTMLElement) {
  const canvas = document.querySelector<HTMLElement>('#creator-network');
  const data = document.querySelector('#creator-map-data')?.textContent;
  if (!canvas || !data) return;
  const graph: MapData = JSON.parse(data);
  const { default: cytoscape } = await import('cytoscape');
  const cy = cytoscape({
    container: canvas,
    elements: elementsFor(graph),
    style: styles,
    layout: { name: 'preset' },
    minZoom: 0.18,
    maxZoom: 3.6,
    selectionType: 'single',
    autounselectify: true,
    boxSelectionEnabled: false,
    userZoomingEnabled: false, // Handled by custom 60fps smooth wheel lerp below
  });

  const overview = root.querySelector<HTMLElement>('[data-map-overview]')!;
  const inspector = root.querySelector<HTMLElement>('[data-map-inspector]')!;
  const close = document.querySelector<HTMLTemplateElement>('#map-close-control')!;
  const backBtn = root.querySelector<HTMLButtonElement>('[data-map-back]');
  const panels = new Map(
    Array.from(document.querySelectorAll<HTMLTemplateElement>('template[data-map-panel]'), panel => [
      panel.dataset.mapPanel!,
      panel,
    ]),
  );
  const scale = root.querySelector<HTMLElement>('[data-map-scale]');
  const search = document.querySelector<HTMLInputElement>('#map-search-input')!;
  const suggestions = document.querySelector<HTMLUListElement>('#map-search-results')!;
  const choices = Array.from(suggestions.querySelectorAll<HTMLLIElement>('li'));

  let relation = '';
  let kind = '';
  let riskOnly = false;
  let dossierMode = 'all';
  let labelMode = 'key';
  let currentLayout = 'network';
  let selectedKey = '';
  let textTerm = '';
  let focusNode = '';
  let suggestionIndex = -1;
  const selectionHistory: string[] = [];
  const basePositions = new Map<string, { x: number; y: number }>();
  let radialPulled = false;

  const saveBasePositions = () => {
    cy.nodes().forEach(node => {
      const pos = node.position();
      basePositions.set(node.id(), { x: pos.x, y: pos.y });
    });
    radialPulled = false;
  };

  const restoreBasePositions = (animate = true) => {
    if (!radialPulled || !basePositions.size) return;
    radialPulled = false;
    cy.nodes().forEach(node => {
      const saved = basePositions.get(node.id());
      if (!saved) return;
      if (animate) {
        node.stop().animate({ position: saved }, { duration: 420, easing: 'ease-out-cubic' });
      } else {
        node.position(saved);
      }
    });
  };

  const fromInput = root.querySelector<HTMLInputElement>('#map-from')!;
  const toInput = root.querySelector<HTMLInputElement>('#map-to')!;
  const undatedInput = root.querySelector<HTMLInputElement>('[name=undated]')!;
  const recordEdges = new Map(graph.edges.flatMap(edge => edge.records.map(record => [record.id, edge.id])));
  let visibleRecordIds = new Set<string>();
  const normalized = (value: string) =>
    value.normalize('NFKC').toLowerCase().trim().replace(/[ʻ‘’ʼ`]/g, "'");

  const compactViewport = () => canvas.clientWidth < 520;

  // Smooth 60fps wheel zoom state
  let targetZoom = cy.zoom();
  let zoomAnchor = { x: canvas.clientWidth / 2, y: canvas.clientHeight / 2 };
  let zoomRaf = 0;

  // Dynamic screen-space font & node scaling so labels are ALWAYS crisp and large at any zoom level
  const syncReadableTypography = () => {
    const z = Math.max(0.22, Math.min(2.5, cy.zoom()));
    const baseFont = Math.min(28, Math.max(11, Math.round(11.5 / z)));
    const neighborFont = Math.min(32, Math.max(12, Math.round(12.5 / z)));
    const selectedFont = Math.min(38, Math.max(14.5, Math.round(15 / z)));
    const maxW = `${Math.round(145 / z)}px`;

    cy.batch(() => {
      cy.nodes()
        .not('.map-selected, .map-neighbor')
        .style({ 'font-size': baseFont, 'text-max-width': maxW });
      cy.nodes('.map-neighbor').style({
        'font-size': neighborFont,
        'text-max-width': `${Math.round(122 / z)}px`,
      });
      cy.nodes('.map-selected').style({
        'font-size': selectedFont,
        'text-max-width': `${Math.round(185 / z)}px`,
      });
    });
  };

  const updateScale = () => {
    syncReadableTypography();
    if (!scale) return;
    const pan = cy.pan();
    scale.textContent = `ZOOM ×${cy.zoom().toFixed(2)} · X ${Math.round(pan.x)} · Y ${Math.round(pan.y)} · ${currentLayout.toUpperCase()}`;
  };

  const cancelSmoothWheel = () => {
    if (zoomRaf) {
      cancelAnimationFrame(zoomRaf);
      zoomRaf = 0;
    }
    targetZoom = cy.zoom();
  };

  canvas.addEventListener(
    'wheel',
    (event: WheelEvent) => {
      event.preventDefault();
      cy.stop();
      const rect = canvas.getBoundingClientRect();
      zoomAnchor = {
        x: event.clientX - rect.left,
        y: event.clientY - rect.top,
      };
      if (!zoomRaf) targetZoom = cy.zoom();
      const delta = -event.deltaY;
      const factor = Math.exp(delta * 0.0016);
      targetZoom = Math.min(cy.maxZoom(), Math.max(cy.minZoom(), targetZoom * factor));

      if (!zoomRaf) {
        const tick = () => {
          const current = cy.zoom();
          const diff = targetZoom - current;
          if (Math.abs(diff) < 0.0015) {
            cy.zoom({ level: targetZoom, renderedPosition: zoomAnchor });
            zoomRaf = 0;
            updateScale();
            return;
          }
          const next = current + diff * 0.24;
          cy.zoom({ level: next, renderedPosition: zoomAnchor });
          updateScale();
          zoomRaf = requestAnimationFrame(tick);
        };
        zoomRaf = requestAnimationFrame(tick);
      }
    },
    { passive: false },
  );

  const fit = (animate = true) => {
    cancelSmoothWheel();
    const visible = cy.elements(':visible');
    if (!visible.length) return;
    const pad = compactViewport() ? 32 : 68;
    if (animate) {
      cy.stop().animate(
        { fit: { eles: visible, padding: pad } },
        { duration: 580, easing: 'ease-out-cubic', complete: updateScale },
      );
    } else {
      cy.fit(visible, pad);
      updateScale();
    }
  };

  const focusCameraOnSelection = (key: string) => {
    if (!key) return;
    cancelSmoothWheel();
    const el = selectedElement();
    if (!el.length || el.hasClass('map-hidden')) return;

    if (key.startsWith('node=') && el.isNode()) {
      cy.resize();
      restoreBasePositions(false);
      saveBasePositions();
      const centerPos = { ...el.position() };
      const neighbors = el
        .neighborhood(':visible')
        .nodes()
        .not(el)
        .sort((a, b) => (b as NodeSingular).degree() - (a as NodeSingular).degree());
      const count = neighbors.length;
      let outerSpan = 210;
      if (count > 0) {
        radialPulled = true;
        const staggered = count >= 6;
        const innerR = staggered ? 175 : Math.max(150, 105 + count * 14);
        const outerR = staggered ? 275 : innerR;
        outerSpan = outerR + 75;
        neighbors.forEach((n, idx) => {
          const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / count;
          const r = staggered && idx % 2 === 1 ? outerR : innerR;
          const targetPos = {
            x: centerPos.x + r * 1.08 * Math.cos(angle),
            y: centerPos.y + r * Math.sin(angle),
          };
          n.stop().animate({ position: targetPos }, { duration: 480, easing: 'ease-out-cubic' });
        });
      }
      // Compute exact target zoom & pan mathematically so camera zooms in simultaneously with radial pull
      const stageW = Math.max(360, cy.width() - (compactViewport() ? 44 : 76));
      const stageH = Math.max(360, cy.height() - (compactViewport() ? 92 : 124));
      const idealZoom = Math.min(
        1.06,
        Math.max(0.76, Math.min(stageW, stageH) / (outerSpan * 2.05)),
      );
      cy.stop().animate(
        {
          zoom: idealZoom,
          pan: {
            x: cy.width() / 2 - centerPos.x * idealZoom,
            y: cy.height() / 2 - centerPos.y * idealZoom,
          },
        },
        {
          duration: 520,
          easing: 'ease-out-cubic',
          complete: updateScale,
        },
      );
      return;
    }

    const focusSet = el.union(el.connectedNodes(':visible'));
    const pad = compactViewport() ? 55 : 95;
    cy.stop().animate(
      { fit: { eles: focusSet.length ? focusSet : el, padding: pad } },
      { duration: 580, easing: 'ease-out-cubic', complete: updateScale },
    );
  };

  const syncLayoutButtons = (mode: string) => {
    currentLayout = mode;
    root.querySelectorAll<HTMLButtonElement>('[data-map-layout]').forEach(btn => {
      const isActive = btn.dataset.mapLayout === mode;
      btn.setAttribute('aria-pressed', String(isActive));
      const rawText = (btn.textContent ?? '').replace(/^[●○]\s*/, '');
      btn.textContent = `${isActive ? '●' : '○'} ${rawText}`;
    });
    updateScale();
  };

  const renderLayout = (mode: string, animate = true) => {
    cancelSmoothWheel();
    syncLayoutButtons(mode);
    const pad = compactViewport() ? 36 : 68;
    const sel = selectedElement();
    const focalId = sel.length && sel.isNode() ? sel.id() : focusNode;

    if (mode === 'orbit' || mode === 'radial') {
      const centerNode = focalId ? cy.getElementById(focalId) : null;
      const connectedIds = new Set<string>(
        centerNode && centerNode.length
          ? centerNode.closedNeighborhood().nodes().map(n => n.id())
          : [],
      );
      cy.layout({
        name: 'concentric',
        animate,
        animationDuration: animate ? 620 : 0,
        animationEasing: 'ease-out-cubic',
        fit: true,
        padding: pad,
        minNodeSpacing: 52,
        concentric: (node: NodeSingular) => {
          if (focalId && node.id() === focalId) return 1000;
          if (focalId && connectedIds.has(node.id())) return 500 + node.degree();
          return node.degree();
        },
        levelWidth: () => 3,
      }).run();
    } else if (mode === 'clusters') {
      const ringWeight: Record<string, number> = {
        investigated: 70,
        promo_network: 55,
        learning_center: 42,
        it_course: 38,
        educator: 34,
        creator: 24,
      };
      cy.layout({
        name: 'concentric',
        animate,
        animationDuration: animate ? 620 : 0,
        animationEasing: 'ease-out-cubic',
        fit: true,
        padding: pad,
        minNodeSpacing: 48,
        concentric: (node: NodeSingular) =>
          node.data('high_risk') ? 85 : (ringWeight[node.data('kind')] ?? 12),
        levelWidth: () => 12,
      }).run();
    } else if (mode === 'flow') {
      cy.layout({
        name: 'breadthfirst',
        directed: true,
        animate,
        animationDuration: animate ? 620 : 0,
        animationEasing: 'ease-out-cubic',
        fit: true,
        padding: pad,
        spacingFactor: 1.25,
      }).run();
    } else {
      cy.layout({
        name: 'cose',
        animate: false,
        fit: false,
        randomize: false,
        componentSpacing: 72,
        nodeDimensionsIncludeLabels: true,
        nodeRepulsion: () => 115000,
        idealEdgeLength: () => 148,
        edgeElasticity: () => 95,
        gravity: 0.26,
        numIter: 950,
      }).run();
      saveBasePositions();
      fit(animate);
    }
    return mode;
  };

  function selectedElement() {
    const recordSelected = selectedKey.startsWith('record=');
    const id = selectedKey.slice(selectedKey.indexOf('=') + 1);
    return cy.getElementById(recordSelected ? recordEdges.get(id) ?? '' : id);
  }

  function updateHighlights() {
    const selection = selectedElement();
    const isNodeSel = selectedKey.startsWith('node=') && selection.length > 0;
    const nearby = isNodeSel
      ? selection.closedNeighborhood()
      : selection.union(selection.connectedNodes());
    const neighborNodes = isNodeSel
      ? selection.neighborhood().nodes()
      : selection.connectedNodes();
    const connectedEdges = isNodeSel
      ? selection.connectedEdges(':visible')
      : selection.isEdge()
        ? selection
        : cy.collection();

    const matchingEdges = cy
      .edges(':visible')
      .filter(edge => !kind || edge.source().data('kind') === kind || edge.target().data('kind') === kind);
    const matching = matchingEdges.union(matchingEdges.connectedNodes());
    if (kind) matching.merge(cy.nodes().filter(node => node.data('kind') === kind));

    cy.batch(() => {
      cy.elements().removeClass('map-selected map-neighbor map-connected-edge map-dim');
      selection.addClass('map-selected');
      neighborNodes.not(selection).addClass('map-neighbor');
      connectedEdges.addClass('map-connected-edge');

      if (kind) cy.elements().difference(matching.union(selection)).addClass('map-dim');
      if (selection.length) cy.elements().difference(nearby).addClass('map-dim');

      cy.nodes().toggleClass('map-label', false);
      const wide = !compactViewport();
      cy.nodes()
        .filter(
          node =>
            labelMode === 'all' ||
            (labelMode === 'key' && (node.degree() >= 2 || (wide && node.data('kind') !== 'creator'))),
        )
        .addClass('map-label');
    });

    if (backBtn) {
      backBtn.hidden = !selectedKey && !focusNode;
    }
    syncReadableTypography();
  }

  function updateRecordLists() {
    root.querySelectorAll<HTMLElement>('[data-record-id]').forEach(link => {
      const row = link.closest('li') ?? link;
      row.hidden = !visibleRecordIds.has(link.dataset.recordId!);
    });
    root.querySelectorAll<HTMLElement>('[data-group-count]').forEach(count => {
      count.textContent = String(cy.getElementById(count.dataset.groupCount!).data('visibleCount'));
    });
  }

  function matchesDossier(data: MapEdge, record: Observation): boolean {
    if (dossierMode === 'all') return true;
    if (dossierMode === 'scandal') return Boolean(record.high_risk || data.high_risk);
    if (dossierMode === 'edtech') {
      return ['teaches_at', 'instructs_course', 'offers_course'].includes(data.kind);
    }
    if (dossierMode === 'promo_rings') {
      return ['network_member', 'high_risk_promo', 'contact', 'affiliated_with'].includes(data.kind);
    }
    if (dossierMode === 'founders') {
      return ['founding', 'campaign'].includes(data.kind);
    }
    if (dossierMode === 'archive') {
      return Boolean(record.date && record.date <= '2024-12-31');
    }
    return true;
  }

  function applyFilters() {
    const start = fromInput.value;
    const end = toInput.value;
    const sources = new Set<string>();
    visibleRecordIds = new Set();
    const hasFilters = Boolean(
      relation ||
        riskOnly ||
        dossierMode !== 'all' ||
        start ||
        end ||
        textTerm ||
        !undatedInput.checked ||
        focusNode,
    );
    cy.batch(() => {
      for (const edge of cy.edges()) {
        const data = edge.data() as MapEdge;
        const matching = data.records.filter(
          record =>
            (!relation || data.kind === relation) &&
            (!riskOnly || Boolean(record.high_risk || data.high_risk)) &&
            matchesDossier(data, record) &&
            (!textTerm || record.lookup.includes(textTerm)) &&
            (!focusNode || data.source === focusNode || data.target === focusNode) &&
            (record.date
              ? (!start || record.date >= start) && (!end || record.date <= end)
              : undatedInput.checked),
        );
        edge.data('visibleCount', matching.length);
        edge.data('edgeBadge', computeEdgeBadge(data.kind_label, data.kind, matching.length));
        edge.toggleClass('map-hidden', matching.length === 0);
        for (const record of matching) {
          visibleRecordIds.add(record.id);
          sources.add(record.url);
        }
      }
      const connected = cy.edges().not('.map-hidden').connectedNodes();
      cy.nodes().forEach(node => {
        node.toggleClass('map-hidden', hasFilters && !connected.contains(node));
      });
    });
    root.querySelectorAll('[data-visible-count], [data-visible-records]').forEach(item => {
      item.textContent = String(visibleRecordIds.size);
    });
    root.querySelector('[data-visible-nodes]')!.textContent = String(cy.nodes().not('.map-hidden').length);
    root.querySelector('[data-visible-sources]')!.textContent = String(sources.size);
    root.querySelector<HTMLElement>('.map-empty-notice')!.hidden = visibleRecordIds.size > 0;
    root.querySelector<HTMLButtonElement>('[data-map-reset-focus]')!.hidden = !focusNode;
    root.querySelectorAll<HTMLButtonElement>('[data-filter-relation]').forEach(button => {
      button.setAttribute(
        'aria-pressed',
        String(!riskOnly && dossierMode === 'all' && button.dataset.filterRelation === relation),
      );
    });
    root.querySelectorAll<HTMLButtonElement>('[data-filter-risk]').forEach(button => {
      button.setAttribute('aria-pressed', String(riskOnly));
    });
    root.querySelectorAll<HTMLButtonElement>('[data-map-dossier]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.mapDossier === dossierMode));
    });
    updateRecordLists();
    updateHighlights();
  }

  function syncQuery(push: boolean) {
    const url = new URL(location.href);
    for (const [key, value] of [
      ['kind', relation],
      ['risk', riskOnly ? '1' : ''],
      ['from', fromInput.value],
      ['to', toInput.value],
      ['undated', undatedInput.checked ? '' : '0'],
      ['focus', focusNode],
    ]) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    if (push) history.pushState(null, '', url);
    root.querySelectorAll<HTMLAnchorElement>('[data-ledger-link]').forEach(link => {
      link.search = url.search;
    });
  }

  function readQuery() {
    const query = new URLSearchParams(location.search);
    const value = (key: string) => query.getAll(key).at(-1) ?? '';
    relation = value('kind');
    riskOnly = value('risk') === '1';
    textTerm = normalized(value('q'));
    fromInput.value = value('from');
    toInput.value = value('to');
    undatedInput.checked = value('undated') !== '0';
    focusNode = value('focus');
    applyFilters();
    syncQuery(false);
  }

  function showSelection(key: string, reveal: boolean, animateCamera = false) {
    const panel = panels.get(key);
    selectedKey = panel ? key : '';
    inspector.hidden = !panel;
    overview.hidden = Boolean(panel);
    root.classList.toggle('has-selection', Boolean(panel));
    inspector.replaceChildren();
    if (panel) inspector.append(close.content.cloneNode(true), panel.content.cloneNode(true));
    const outside = inspector.querySelector<HTMLElement>('[data-selection-outside]');
    if (outside)
      outside.hidden = selectedKey.startsWith('record=')
        ? visibleRecordIds.has(selectedKey.slice('record='.length))
        : !selectedElement().hasClass('map-hidden');
    updateRecordLists();
    updateHighlights();
    if (animateCamera) {
      if (selectedKey) {
        focusCameraOnSelection(selectedKey);
      } else {
        restoreBasePositions(true);
        window.setTimeout(() => fit(true), 80);
      }
    }
    if (reveal) {
      (panel ? inspector : overview).querySelector<HTMLElement>('.inspector-title')?.focus({ preventScroll: true });
      if (panel && window.matchMedia('(max-width: 760px)').matches) inspector.scrollIntoView({ block: 'start' });
    }
  }

  function select(key: string, reveal = true, animateCamera = true) {
    if (selectedKey && selectedKey !== key && key) {
      selectionHistory.push(selectedKey);
    } else if (!key) {
      selectionHistory.length = 0;
    }
    const hash = key ? `#${key}` : location.pathname + location.search;
    if (location.hash !== (key ? hash : '')) history.pushState(null, '', hash);
    showSelection(key, reveal, animateCamera);
  }

  function searchChoices() {
    const term = search.value
      .normalize('NFKC')
      .toLowerCase()
      .trim()
      .replace(/^@/, '')
      .replace(/[ʻ‘’ʼ`]/g, "'");
    let count = 0;
    for (const choice of choices) {
      const match = term && choice.dataset.searchKey?.includes(term) && count < 9;
      choice.hidden = !match;
      if (match) count += 1;
    }
    suggestions.hidden = count === 0;
    search.setAttribute('aria-expanded', String(count > 0));
    suggestionIndex = -1;
    search.removeAttribute('aria-activedescendant');
    choices.forEach(choice => choice.querySelector('a')?.setAttribute('aria-selected', 'false'));
  }

  let searchLogTimer: number | undefined;
  search.addEventListener('input', () => {
    searchChoices();
    window.clearTimeout(searchLogTimer);
    const term = search.value.trim();
    if (term.length >= 2) {
      searchLogTimer = window.setTimeout(() => {
        trackEvent({ event_type: 'search_query', search_term: term });
      }, 650);
    }
  });
  search.addEventListener('focus', searchChoices);
  search.form?.addEventListener('focusout', event => {
    if (!search.form?.contains(event.relatedTarget as Node)) {
      suggestions.hidden = true;
      search.setAttribute('aria-expanded', 'false');
    }
  });
  search.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !suggestions.hidden) {
      event.preventDefault();
      search.form?.requestSubmit();
      return;
    }
    if (!['ArrowDown', 'ArrowUp'].includes(event.key) || suggestions.hidden) return;
    event.preventDefault();
    const visible = choices.filter(choice => !choice.hidden);
    const step = event.key === 'ArrowDown' ? 1 : -1;
    suggestionIndex = (suggestionIndex + step + visible.length) % visible.length;
    choices.forEach(choice => choice.querySelector('a')?.setAttribute('aria-selected', 'false'));
    const active = visible[suggestionIndex]?.querySelector<HTMLAnchorElement>('a');
    if (active) {
      active.setAttribute('aria-selected', 'true');
      search.setAttribute('aria-activedescendant', active.id);
    }
  });
  search.form?.addEventListener('submit', event => {
    const first =
      suggestions.querySelector<HTMLAnchorElement>('a[aria-selected=true]') ??
      suggestions.querySelector<HTMLAnchorElement>('li:not([hidden]) a');
    if (suggestions.hidden || !first) return;
    event.preventDefault();
    first.click();
  });
  document.addEventListener('keydown', event => {
    if (
      event.key === '/' &&
      !event.altKey &&
      !event.ctrlKey &&
      !event.metaKey &&
      !document.activeElement?.matches('input, textarea, [contenteditable]')
    ) {
      event.preventDefault();
      search.focus();
    }
    if (event.key === 'Escape' && !suggestions.hidden) {
      suggestions.hidden = true;
      search.setAttribute('aria-expanded', 'false');
      search.focus();
      suggestions.hidden = true;
    } else if (event.key === 'Escape' && selectedKey) {
      select('');
    }
  });

  document.addEventListener('click', event => {
    if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
      return;
    const focusControl = event.target.closest<HTMLButtonElement>('[data-map-focus]');
    if (focusControl) {
      const targetNode = focusControl.dataset.mapFocus ?? '';
      focusNode = focusNode === targetNode ? '' : targetNode;
      applyFilters();
      syncQuery(true);
      if (focusNode) {
        renderLayout('orbit', true);
      } else {
        renderLayout('network', true);
      }
      return;
    }
    const item = event.target.closest<HTMLElement>('[data-map-select]');
    if (!item) return;
    event.preventDefault();
    if (suggestions.contains(item)) {
      search.value = '';
      suggestions.hidden = true;
      search.setAttribute('aria-expanded', 'false');
    }
    select(item.dataset.mapSelect ?? '');
  });

  backBtn?.addEventListener('click', () => {
    if (focusNode) {
      focusNode = '';
      applyFilters();
      syncQuery(true);
    }
    const previous = selectionHistory.pop();
    if (previous) {
      showSelection(previous, true, true);
    } else {
      select('');
    }
  });

  document.querySelectorAll<HTMLAnchorElement>('.map-locales a').forEach(link => {
    link.addEventListener('click', () => {
      link.hash = location.hash;
    });
  });
  window.addEventListener('popstate', () => {
    readQuery();
    showSelection(location.hash.slice(1), false, true);
  });
  window.addEventListener('hashchange', () => showSelection(location.hash.slice(1), false, true));

  cy.on('tap', 'node, edge', event => {
    const id = String(event.target.id());
    if (event.target.isNode()) {
      trackEvent({ event_type: 'node_click', entity_slug: id.replace(/^(creator|target)-/, '') });
      return select(`node=${id}`);
    }
    const records = (event.target.data('records') as Observation[]).filter(record =>
      visibleRecordIds.has(record.id),
    );
    if (records[0]) trackEvent({ event_type: 'connection_click', connection_slug: records[0].id });
    select(records.length === 1 ? `record=${records[0].id}` : `connection=${id}`);
  });
  cy.on('tap', event => {
    if (event.target === cy && selectedKey) select('');
  });
  cy.on('mouseover', 'node, edge', event => {
    event.target.addClass('map-hover');
    canvas.classList.add('map-hovering');
  });
  cy.on('mouseout', 'node, edge', event => {
    event.target.removeClass('map-hover');
    canvas.classList.remove('map-hovering');
  });
  cy.on('zoom pan', updateScale);
  new ResizeObserver(() => cy.resize()).observe(canvas);

  wireButtons(root, 'filter-relation', value => {
    select('', false, false);
    relation = value;
    riskOnly = false;
    dossierMode = 'all';
    trackEvent({ event_type: 'filter_apply', metadata: { kind: value || 'all' } });
    applyFilters();
    syncQuery(true);
    fit(true);
  });
  root.querySelectorAll<HTMLButtonElement>('[data-filter-risk]').forEach(button => {
    button.addEventListener('click', () => {
      select('', false, false);
      riskOnly = !riskOnly;
      dossierMode = riskOnly ? 'scandal' : 'all';
      if (riskOnly) relation = '';
      trackEvent({ event_type: 'filter_apply', metadata: { risk: riskOnly } });
      applyFilters();
      syncQuery(true);
      fit(true);
    });
  });
  wireButtons(root, 'map-dossier', value => {
    select('', false, false);
    dossierMode = value || 'all';
    relation = '';
    riskOnly = dossierMode === 'scandal';
    trackEvent({ event_type: 'filter_apply', metadata: { dossier: dossierMode } });
    applyFilters();
    syncQuery(true);
    fit(true);
    return dossierMode;
  });
  wireButtons(root, 'filter-kind', value => {
    kind = kind === value ? '' : value;
    updateHighlights();
    return kind;
  });
  wireButtons(root, 'map-labels', value => {
    labelMode = value;
    updateHighlights();
  });
  wireButtons(root, 'map-layout', value => renderLayout(value, true));
  root.querySelector('[data-map-dates]')?.addEventListener('change', () => {
    toInput.min = fromInput.value;
    if (!toInput.reportValidity()) return;
    select('', false, false);
    applyFilters();
    syncQuery(true);
    fit(true);
  });
  root.querySelector('[data-map-dates]')?.addEventListener('submit', event => event.preventDefault());
  root.querySelector('[data-map-reset-focus]')?.addEventListener('click', () => {
    focusNode = '';
    applyFilters();
    syncQuery(true);
    fit(true);
  });
  root.querySelectorAll<HTMLButtonElement>('[data-map-zoom]').forEach(button => {
    button.addEventListener('click', () => {
      if (button.dataset.mapZoom === 'fit') return fit(true);
      smoothStepZoom(cy, button.dataset.mapZoom === 'in' ? 1.38 : 0.72, updateScale, cancelSmoothWheel);
    });
  });

  readQuery();
  renderLayout('network', false);
  const initialHash = location.hash.slice(1);
  showSelection(initialHash, false, Boolean(initialHash));
  updateScale();
  root.dataset.mapReady = 'true';
}

function wireButtons(root: HTMLElement, attribute: string, change: (value: string) => string | void) {
  const buttons = root.querySelectorAll<HTMLButtonElement>(`[data-${attribute}]`);
  for (const button of buttons) {
    button.addEventListener('click', () => {
      const value = button.getAttribute(`data-${attribute}`) ?? '';
      const active = change(value) ?? value;
      buttons.forEach(item =>
        item.setAttribute('aria-pressed', String(item.getAttribute(`data-${attribute}`) === active)),
      );
    });
  }
}

function smoothStepZoom(
  cy: Core,
  factor: number,
  onComplete: () => void,
  cancelWheel: () => void,
) {
  cancelWheel();
  const level = Math.min(cy.maxZoom(), Math.max(cy.minZoom(), cy.zoom() * factor));
  cy.stop().animate(
    {
      zoom: {
        level,
        renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
      },
    },
    { duration: 360, easing: 'ease-out-cubic', complete: onComplete },
  );
}
