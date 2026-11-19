import type { Core, ElementDefinition, NodeSingular, StylesheetJson } from 'cytoscape';
import { trackEvent } from './analytics';

type MapNode = {
  id: string;
  label: string;
  kind: string;
  sector?: string;
  degree: number;
  risk_level?: string;
  high_risk?: boolean;
  platform?: string;
  specialty?: string;
  year_span?: string;
};
type Observation = { id: string; date: string; url: string; lookup: string; sector?: string; high_risk?: boolean };
type MapEdge = {
  id: string;
  source: string;
  target: string;
  kind: string;
  kind_label?: string;
  sector?: string;
  high_risk?: boolean;
  records: Observation[];
};
type MapData = { nodes: MapNode[]; edges: MapEdge[] };

// Archival cartography palette (ink & mineral pigments on warm paper)
const nodeColors: Record<string, string> = {
  creator: '#1B436E',
  brand: '#8F6214',
  company: '#8F6214',
  organization: '#7A5416',
  public_figure: '#1B436E',
  event: '#6D4C7D',
  media: '#6D4C7D',
  agency: '#4E5D6C',
  learning_center: '#1F5E3B',
  it_course: '#1F5E3B',
  educator: '#1F5E3B',
  promo_network: '#4E5D6C',
  investigated: '#B53D24',
};

const edgeColors: Record<string, string> = {
  promotion: '#1B436E',
  campaign: '#8F6214',
  collaboration: '#1F5E3B',
  credit: '#6D4C7D',
  award: '#8C8579',
  contact: '#4E5D6C',
  founding: '#B53D24',
  teaches_at: '#1F5E3B',
  instructs_course: '#1F5E3B',
  offers_course: '#1F5E3B',
  network_member: '#4E5D6C',
  high_risk_promo: '#B53D24',
  affiliated_with: '#4E5D6C',
};

const styles: StylesheetJson = [
  {
    selector: 'node',
    style: {
      'background-color': 'data(color)',
      'border-width': 2,
      'border-color': '#FFFDF9',
      'width': 'mapData(degree, 1, 14, 18, 44)',
      'height': 'mapData(degree, 1, 14, 18, 44)',
      'font-family': '"IBM Plex Sans", -apple-system, BlinkMacSystemFont, sans-serif',
      'font-size': 12.5,
      'font-weight': 600,
      'color': '#161614',
      'text-margin-y': 7,
      'text-valign': 'bottom',
      'text-wrap': 'wrap',
      'text-max-width': '160px',
      'text-background-color': '#F6F3EC',
      'text-background-opacity': 0.92,
      'text-background-padding': '3px',
      'text-background-shape': 'roundrectangle',
      'min-zoomed-font-size': 0,
    },
  },
  {
    selector: 'node[kind = "creator"]',
    style: {
      'background-color': '#FFFDF9',
      'border-width': 3,
      'border-color': '#1B436E',
    },
  },
  { selector: 'node[kind = "media"]', style: { 'shape': 'diamond' } },
  { selector: 'node[kind = "learning_center"]', style: { 'shape': 'round-rectangle' } },
  { selector: 'node[kind = "it_course"]', style: { 'shape': 'hexagon' } },
  {
    selector: 'node[?high_risk]',
    style: {
      'border-width': 3.5,
      'border-color': '#B53D24',
    },
  },
  {
    selector: 'node.map-label, node.map-hover, node.map-selected, node.map-neighbor',
    style: { 'label': 'data(label)' },
  },
  {
    selector: 'node.map-neighbor',
    style: {
      'border-width': 3,
      'border-color': '#161614',
      'font-weight': 700,
      'z-index': 20,
    },
  },
  {
    selector: 'node.map-hover',
    style: {
      'border-width': 3.5,
      'border-color': '#1B436E',
      'color': '#1B436E',
      'z-index': 28,
    },
  },
  {
    selector: 'node.map-selected',
    style: {
      'width': 42,
      'height': 42,
      'border-width': 4,
      'border-color': '#161614',
      'color': '#1B436E',
      'font-weight': 700,
      'z-index': 35,
    },
  },
  {
    selector: 'edge',
    style: {
      'curve-style': 'bezier',
      'control-point-step-size': 36,
      'line-color': 'data(color)',
      'target-arrow-color': 'data(color)',
      'target-arrow-shape': 'triangle',
      'arrow-scale': 0.75,
      'width': 1.5,
      'opacity': 0.55,
      'font-family': '"IBM Plex Mono", Consolas, monospace',
      'font-size': 10,
      'font-weight': 600,
      'color': '#161614',
      'text-background-color': '#F6F3EC',
      'text-background-opacity': 0.94,
      'text-background-padding': '3px',
    },
  },
  {
    selector: 'edge[visibleCount > 1]',
    style: {
      'label': 'data(visibleCount)',
      'color': '#1B436E',
    },
  },
  {
    selector: 'edge[kind = "award"], edge[kind = "affiliated_with"]',
    style: { 'line-style': 'dashed', 'line-dash-pattern': [5, 4] },
  },
  {
    selector: 'edge.map-connected-edge',
    style: { 'width': 2.5, 'opacity': 0.92, 'z-index': 18 },
  },
  {
    selector: 'edge.map-hover, edge.map-selected',
    style: {
      'width': 3.2,
      'opacity': 1,
      'label': 'data(edgeBadge)',
      'color': '#1B436E',
      'z-index': 28,
    },
  },
  { selector: '.map-dim', style: { 'opacity': 0.14 } },
  { selector: '.map-hidden', style: { 'display': 'none' } },
];

function computeEdgeBadge(kindLabel: string | undefined, kind: string, count: number): string {
  const base = kindLabel || kind.replace(/_/g, ' ');
  return count > 1 ? `${base} ×${count}` : base;
}

function elementsFor(graph: MapData): ElementDefinition[] {
  return [
    ...graph.nodes.map((node, index) => {
      const angle = index * Math.PI * (3 - Math.sqrt(5));
      const radius = 44 * Math.sqrt(index + 1);
      return {
        data: { ...node, color: nodeColors[node.kind] ?? '#5C584F' },
        position: { x: radius * Math.cos(angle), y: radius * Math.sin(angle) },
      };
    }),
    ...graph.edges.map(edge => ({
      data: {
        ...edge,
        visibleCount: edge.records.length,
        edgeBadge: computeEdgeBadge(edge.kind_label, edge.kind, edge.records.length),
        color: edgeColors[edge.kind] ?? '#5C584F',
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
    minZoom: 0.22,
    maxZoom: 3.2,
    selectionType: 'single',
    autounselectify: true,
    boxSelectionEnabled: false,
    userZoomingEnabled: false,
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
  let sector = '';
  let kind = '';
  let labelMode = 'key';
  let currentLayout = 'network';
  let selectedKey = '';
  let textTerm = '';
  let focusNode = '';
  let suggestionIndex = -1;
  const selectionHistory: string[] = [];

  const fromInput = root.querySelector<HTMLInputElement>('#map-from')!;
  const toInput = root.querySelector<HTMLInputElement>('#map-to')!;
  const undatedInput = root.querySelector<HTMLInputElement>('[name=undated]')!;
  const recordEdges = new Map(graph.edges.flatMap(edge => edge.records.map(record => [record.id, edge.id])));
  let visibleRecordIds = new Set<string>();
  const normalized = (value: string) =>
    value.normalize('NFKC').toLowerCase().trim().replace(/[ʻ‘’ʼ`´]/g, "'");

  const compactViewport = () => canvas.clientWidth < 520;

  let targetZoom = cy.zoom();
  let zoomAnchor = { x: canvas.clientWidth / 2, y: canvas.clientHeight / 2 };
  let zoomRaf = 0;

  const updateScale = () => {
    if (!scale) return;
    scale.textContent = `×${cy.zoom().toFixed(2)} · ${currentLayout.toUpperCase()}`;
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
      zoomAnchor = { x: event.clientX - rect.left, y: event.clientY - rect.top };
      if (!zoomRaf) targetZoom = cy.zoom();
      const factor = Math.exp(-event.deltaY * 0.0015);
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
          cy.zoom({ level: current + diff * 0.24, renderedPosition: zoomAnchor });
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
    const pad = compactViewport() ? 28 : 56;
    if (animate) {
      cy.stop().animate({ fit: { eles: visible, padding: pad } }, { duration: 480, easing: 'ease-out-cubic', complete: updateScale });
    } else {
      cy.fit(visible, pad);
      updateScale();
    }
  };

  const renderLayout = (mode: string, animate = true) => {
    cancelSmoothWheel();
    currentLayout = mode;
    root.querySelectorAll<HTMLButtonElement>('[data-map-layout]').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.mapLayout === mode));
    });
    const pad = compactViewport() ? 28 : 56;
    const sel = selectedElement();
    const focalId = sel.length && sel.isNode() ? sel.id() : focusNode;

    if (mode === 'orbit') {
      const centerNode = focalId ? cy.getElementById(focalId) : null;
      const connectedIds = new Set<string>(
        centerNode && centerNode.length ? centerNode.closedNeighborhood().nodes().map(n => n.id()) : [],
      );
      cy.layout({
        name: 'concentric',
        animate,
        animationDuration: animate ? 520 : 0,
        fit: true,
        padding: pad,
        minNodeSpacing: 46,
        concentric: (node: NodeSingular) => {
          if (focalId && node.id() === focalId) return 1000;
          if (focalId && connectedIds.has(node.id())) return 500 + node.degree();
          return node.degree();
        },
        levelWidth: () => 3,
      }).run();
    } else if (mode === 'flow') {
      cy.layout({
        name: 'breadthfirst',
        directed: true,
        animate,
        animationDuration: animate ? 520 : 0,
        fit: true,
        padding: pad,
        spacingFactor: 1.2,
      }).run();
    } else {
      cy.layout({
        name: 'cose',
        animate: false,
        fit: false,
        randomize: false,
        componentSpacing: 68,
        nodeDimensionsIncludeLabels: true,
        nodeRepulsion: () => 95000,
        idealEdgeLength: () => 138,
        edgeElasticity: () => 90,
        gravity: 0.28,
        numIter: 850,
      }).run();
      fit(animate);
    }
    updateScale();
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
    const nearby = isNodeSel ? selection.closedNeighborhood() : selection.union(selection.connectedNodes());
    const neighborNodes = isNodeSel ? selection.neighborhood().nodes() : selection.connectedNodes();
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
            (labelMode === 'key' && (node.degree() >= 2 || (wide && node.data('kind') === 'creator'))),
        )
        .addClass('map-label');
    });

    if (backBtn) backBtn.hidden = !selectedKey && !focusNode;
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

  function applyFilters() {
    const start = fromInput.value;
    const end = toInput.value;
    const sources = new Set<string>();
    visibleRecordIds = new Set();
    const hasFilters = Boolean(relation || sector || start || end || textTerm || !undatedInput.checked || focusNode);

    cy.batch(() => {
      for (const edge of cy.edges()) {
        const data = edge.data() as MapEdge;
        const matching = data.records.filter(
          record =>
            (!relation || data.kind === relation) &&
            (!sector || (record.sector || data.sector) === sector) &&
            (!textTerm || record.lookup.includes(textTerm)) &&
            (!focusNode || data.source === focusNode || data.target === focusNode) &&
            (record.date ? (!start || record.date >= start) && (!end || record.date <= end) : undatedInput.checked),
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
    const nodesEl = root.querySelector('[data-visible-nodes]');
    if (nodesEl) nodesEl.textContent = String(cy.nodes().not('.map-hidden').length);
    const sourcesEl = root.querySelector('[data-visible-sources]');
    if (sourcesEl) sourcesEl.textContent = String(sources.size);
    const emptyEl = root.querySelector<HTMLElement>('.map-empty-notice');
    if (emptyEl) emptyEl.hidden = visibleRecordIds.size > 0;
    const resetEl = root.querySelector<HTMLButtonElement>('[data-map-reset-focus]');
    if (resetEl) resetEl.hidden = !focusNode;

    root.querySelectorAll<HTMLButtonElement>('[data-filter-relation]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.filterRelation === relation));
    });
    root.querySelectorAll<HTMLButtonElement>('[data-filter-sector]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.filterSector === sector));
    });
    updateRecordLists();
    updateHighlights();
  }

  function syncQuery(push: boolean) {
    const url = new URL(location.href);
    for (const [key, value] of [
      ['kind', relation],
      ['sector', sector],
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
    sector = value('sector');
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
    if (outside) {
      outside.hidden = selectedKey.startsWith('record=')
        ? visibleRecordIds.has(selectedKey.slice('record='.length))
        : !selectedElement().hasClass('map-hidden');
    }
    updateRecordLists();
    updateHighlights();
    if (animateCamera) {
      const el = selectedElement();
      if (selectedKey && el.length && !el.hasClass('map-hidden')) {
        const focusSet = selectedKey.startsWith('node=') ? el.closedNeighborhood(':visible') : el.union(el.connectedNodes(':visible'));
        cy.stop().animate(
          { fit: { eles: focusSet.length ? focusSet : el, padding: compactViewport() ? 45 : 85 } },
          { duration: 480, easing: 'ease-out-cubic', complete: updateScale },
        );
      } else {
        fit(true);
      }
    }
    if (reveal) {
      (panel ? inspector : overview).querySelector<HTMLElement>('.inspector-title')?.focus({ preventScroll: true });
    }
  }

  function select(key: string, reveal = true, animateCamera = true) {
    if (selectedKey && selectedKey !== key && key) selectionHistory.push(selectedKey);
    else if (!key) selectionHistory.length = 0;
    const hash = key ? `#${key}` : location.pathname + location.search;
    if (location.hash !== (key ? hash : '')) history.pushState(null, '', hash);
    showSelection(key, reveal, animateCamera);
  }

  function searchChoices() {
    const term = normalized(search.value).replace(/^@/, '');
    let count = 0;
    for (const choice of choices) {
      const match = term && choice.dataset.searchKey?.includes(term) && count < 8;
      choice.hidden = !match;
      if (match) count += 1;
    }
    suggestions.hidden = count === 0;
    search.setAttribute('aria-expanded', String(count > 0));
    suggestionIndex = -1;
    choices.forEach(choice => choice.querySelector('a')?.setAttribute('aria-selected', 'false'));
  }

  search.addEventListener('input', searchChoices);
  search.addEventListener('focus', searchChoices);
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      suggestions.hidden = true;
      return;
    }
    if (suggestions.hidden) return;
    const visible = choices.filter(choice => !choice.hidden);
    if (!visible.length) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      suggestionIndex = (suggestionIndex + (event.key === 'ArrowDown' ? 1 : -1) + visible.length) % visible.length;
      choices.forEach(c => c.querySelector('a')?.setAttribute('aria-selected', 'false'));
      visible[suggestionIndex]?.querySelector('a')?.setAttribute('aria-selected', 'true');
    } else if (event.key === 'Enter') {
      event.preventDefault();
      const target =
        visible[suggestionIndex]?.querySelector<HTMLAnchorElement>('a') ??
        visible[0]?.querySelector<HTMLAnchorElement>('a');
      target?.click();
    }
  });

  document.addEventListener('click', event => {
    if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const focusControl = event.target.closest<HTMLButtonElement>('[data-map-focus]');
    if (focusControl) {
      const targetNode = focusControl.dataset.mapFocus ?? '';
      focusNode = focusNode === targetNode ? '' : targetNode;
      applyFilters();
      syncQuery(true);
      renderLayout(focusNode ? 'orbit' : 'network', true);
      return;
    }
    const item = event.target.closest<HTMLElement>('[data-map-select]');
    if (!item) return;
    event.preventDefault();
    if (suggestions.contains(item)) {
      search.value = '';
      suggestions.hidden = true;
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
    if (previous) showSelection(previous, true, true);
    else select('');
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
    const records = (event.target.data('records') as Observation[]).filter(r => visibleRecordIds.has(r.id));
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

  root.querySelectorAll<HTMLButtonElement>('[data-filter-relation]').forEach(btn => {
    btn.addEventListener('click', () => {
      select('', false, false);
      relation = btn.dataset.filterRelation ?? '';
      trackEvent({ event_type: 'filter_apply', metadata: { kind: relation || 'all' } });
      applyFilters();
      syncQuery(true);
      fit(true);
    });
  });

  root.querySelectorAll<HTMLButtonElement>('[data-filter-sector]').forEach(btn => {
    btn.addEventListener('click', () => {
      select('', false, false);
      const val = btn.dataset.filterSector ?? '';
      sector = sector === val ? '' : val;
      trackEvent({ event_type: 'filter_apply', metadata: { sector: sector || 'all' } });
      applyFilters();
      syncQuery(true);
      fit(true);
    });
  });

  root.querySelectorAll<HTMLButtonElement>('[data-filter-kind]').forEach(btn => {
    btn.addEventListener('click', () => {
      const val = btn.dataset.filterKind ?? '';
      kind = kind === val ? '' : val;
      root.querySelectorAll<HTMLButtonElement>('[data-filter-kind]').forEach(b =>
        b.setAttribute('aria-pressed', String(b.dataset.filterKind === kind)),
      );
      updateHighlights();
    });
  });

  root.querySelectorAll<HTMLButtonElement>('[data-map-labels]').forEach(btn => {
    btn.addEventListener('click', () => {
      labelMode = btn.dataset.mapLabels ?? 'key';
      root.querySelectorAll<HTMLButtonElement>('[data-map-labels]').forEach(b =>
        b.setAttribute('aria-pressed', String(b.dataset.mapLabels === labelMode)),
      );
      updateHighlights();
    });
  });

  root.querySelectorAll<HTMLButtonElement>('[data-map-layout]').forEach(btn => {
    btn.addEventListener('click', () => renderLayout(btn.dataset.mapLayout ?? 'network', true));
  });

  root.querySelector('[data-map-dates]')?.addEventListener('change', () => {
    toInput.min = fromInput.value;
    if (!toInput.reportValidity()) return;
    select('', false, false);
    applyFilters();
    syncQuery(true);
    fit(true);
  });

  root.querySelector('[data-map-reset-focus]')?.addEventListener('click', () => {
    focusNode = '';
    applyFilters();
    syncQuery(true);
    fit(true);
  });

  root.querySelectorAll<HTMLButtonElement>('[data-map-zoom]').forEach(button => {
    button.addEventListener('click', () => {
      if (button.dataset.mapZoom === 'fit') return fit(true);
      smoothStepZoom(cy, button.dataset.mapZoom === 'in' ? 1.35 : 0.74, updateScale, cancelSmoothWheel);
    });
  });

  readQuery();
  renderLayout('network', false);
  const initialHash = location.hash.slice(1);
  showSelection(initialHash, false, Boolean(initialHash));
  updateScale();
  root.dataset.mapReady = 'true';
}

function smoothStepZoom(cy: Core, factor: number, onComplete: () => void, cancelWheel: () => void) {
  cancelWheel();
  const level = Math.min(cy.maxZoom(), Math.max(cy.minZoom(), cy.zoom() * factor));
  cy.stop().animate(
    { zoom: { level, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } } },
    { duration: 320, easing: 'ease-out-cubic', complete: onComplete },
  );
}
