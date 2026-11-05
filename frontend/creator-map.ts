import type { Core, ElementDefinition, StylesheetJson } from 'cytoscape';

type MapNode = { id: string; label: string; kind: string; degree: number };
type Observation = { id: string; date: string; url: string; lookup: string };
type MapEdge = { id: string; source: string; target: string; kind: string; records: Observation[] };
type MapData = { nodes: MapNode[]; edges: MapEdge[] };

const nodeColors: Record<string, string> = {
  creator: '#7bd5df', brand: '#d9ed76', organization: '#e8c58b', event: '#b7a1f5', media: '#efa77f', agency: '#8da9fb',
};
const edgeColors: Record<string, string> = {
  promotion: '#b9d77a', campaign: '#e7ed90', collaboration: '#b2c773',
  credit: '#e5a07d', award: '#a48fd8', contact: '#8da9fb', founding: '#e5bc7b',
};

const styles: StylesheetJson = [
  { selector: 'node', style: {
    'background-color': 'data(color)', 'width': 'mapData(degree, 0, 10, 12, 37)', 'height': 'mapData(degree, 0, 10, 12, 37)',
    'underlay-color': 'data(color)', 'underlay-shape': 'ellipse', 'underlay-opacity': 0.14, 'underlay-padding': 5,
    'font-size': 13, 'font-weight': 500, 'color': '#f2f1ec', 'text-margin-y': 8, 'text-valign': 'bottom',
    'text-wrap': 'wrap', 'text-max-width': '160px',
    'text-outline-color': '#0b0e12', 'text-outline-width': 2, 'min-zoomed-font-size': 6,
  } },
  { selector: 'node[kind = "creator"]', style: { 'border-width': 2, 'border-color': 'data(color)', 'background-color': '#111c22' } },
  { selector: 'node[kind = "media"]', style: { 'shape': 'diamond' } },
  { selector: 'node[degree = 0]', style: { 'opacity': 0.52, 'underlay-opacity': 0 } },
  { selector: 'node.map-label, node.map-hover, node.map-selected', style: { 'label': 'data(label)' } },
  { selector: 'node.map-selected, node.map-hover', style: {
    'underlay-opacity': 0.32, 'underlay-padding': 8, 'border-width': 2, 'border-color': '#f3f2ed', 'z-index': 8,
  } },
  { selector: 'edge', style: {
    'curve-style': 'bezier', 'control-point-step-size': 35,
    'line-color': 'data(color)', 'target-arrow-color': 'data(color)', 'target-arrow-shape': 'triangle',
    'arrow-scale': 0.72, 'width': 1.55, 'opacity': 0.65,
  } },
  { selector: 'edge[visibleCount > 1]', style: {
    'label': 'data(visibleCount)', 'font-size': 12, 'color': '#d7e2be',
    'text-background-color': '#0b0e12', 'text-background-opacity': 1, 'text-background-padding': '3px',
  } },
  { selector: 'edge[kind = "award"]', style: { 'line-style': 'dashed', 'line-dash-pattern': [4, 4] } },
  { selector: 'edge.map-hover, edge.map-selected', style: { 'width': 2.8, 'opacity': 1, 'z-index': 8 } },
  { selector: '.map-dim', style: { 'opacity': 0.13 } },
  { selector: '.map-hidden', style: { 'display': 'none' } },
];

function elementsFor(graph: MapData): ElementDefinition[] {
  return [
    ...graph.nodes.map((node, index) => {
      const angle = index * Math.PI * (3 - Math.sqrt(5));
      const radius = 35 * Math.sqrt(index + 1);
      return {
        data: { ...node, color: nodeColors[node.kind] },
        position: { x: radius * Math.cos(angle), y: radius * Math.sin(angle) },
      };
    }),
    ...graph.edges.map(edge => ({ data: { ...edge, visibleCount: edge.records.length, color: edgeColors[edge.kind] } })),
  ];
}

export async function mountCreatorMap(root: HTMLElement) {
  const canvas = document.querySelector<HTMLElement>('#creator-network');
  const data = document.querySelector('#creator-map-data')?.textContent;
  if (!canvas || !data) return;
  const graph: MapData = JSON.parse(data);
  const { default: cytoscape } = await import('cytoscape');
  const cy = cytoscape({
    container: canvas, elements: elementsFor(graph), style: styles,
    layout: { name: 'preset' }, minZoom: 0.16, maxZoom: 4,
    selectionType: 'single', autounselectify: true, boxSelectionEnabled: false, wheelSensitivity: 0.19,
  });
  const overview = root.querySelector<HTMLElement>('[data-map-overview]')!;
  const inspector = root.querySelector<HTMLElement>('[data-map-inspector]')!;
  const close = document.querySelector<HTMLTemplateElement>('#map-close-control')!;
  const panels = new Map(Array.from(document.querySelectorAll<HTMLTemplateElement>('template[data-map-panel]'),
    panel => [panel.dataset.mapPanel!, panel]));
  const scale = root.querySelector<HTMLElement>('[data-map-scale]');
  const search = document.querySelector<HTMLInputElement>('#map-search-input')!;
  const suggestions = document.querySelector<HTMLUListElement>('#map-search-results')!;
  const choices = Array.from(suggestions.querySelectorAll<HTMLLIElement>('li'));
  let relation = '';
  let kind = '';
  let labelMode = 'key';
  let selectedKey = '';
  let textTerm = '';
  let focusNode = '';
  let suggestionIndex = -1;
  const fromInput = root.querySelector<HTMLInputElement>('#map-from')!;
  const toInput = root.querySelector<HTMLInputElement>('#map-to')!;
  const undatedInput = root.querySelector<HTMLInputElement>('[name=undated]')!;
  const recordEdges = new Map(graph.edges.flatMap(edge => edge.records.map(record => [record.id, edge.id])));
  let visibleRecordIds = new Set<string>();
  const normalized = (value: string) => value.normalize('NFKC').toLowerCase().trim().replace(/[ʻ‘’ʼ`]/g, "'");

  const compactViewport = () => canvas.clientWidth < 500;
  const fit = () => {
    const compact = compactViewport();
    cy.fit(cy.elements(':visible'), compact ? 24 : 55);
    // Keep initial labels readable on a fitted canvas. They scale normally once the reader zooms.
    cy.nodes().style('font-size', Math.min(36, Math.max(13, (compact ? 9 : 11) / cy.zoom())));
  };
  const updateScale = () => { if (scale) scale.textContent = `×${cy.zoom().toFixed(2)}`; };
  const renderLayout = (mode: string) => {
    if (mode === 'orbit') {
      cy.layout({ name: 'concentric', fit: false, padding: 42, minNodeSpacing: 38,
        concentric: node => node.degree(), levelWidth: () => 2 }).run();
    } else {
      cy.layout({ name: 'cose', animate: false, fit: false, randomize: false,
        componentSpacing: 38, nodeDimensionsIncludeLabels: true, nodeRepulsion: () => 36000,
        idealEdgeLength: () => 65, edgeElasticity: () => 110, gravity: 0.45, numIter: 800 }).run();
    }
    fit();
  };

  function selectedElement() {
    const recordSelected = selectedKey.startsWith('record=');
    const id = selectedKey.slice(selectedKey.indexOf('=') + 1);
    return cy.getElementById(recordSelected ? recordEdges.get(id) ?? '' : id);
  }

  function updateHighlights() {
    const selection = selectedElement();
    const nearby = selectedKey.startsWith('node=') ? selection.closedNeighborhood()
      : selection.union(selection.connectedNodes());
    const matchingEdges = cy.edges(':visible').filter(edge => !kind || edge.source().data('kind') === kind || edge.target().data('kind') === kind);
    const matching = matchingEdges.union(matchingEdges.connectedNodes());
    if (kind) matching.merge(cy.nodes().filter(node => node.data('kind') === kind));
    cy.batch(() => {
      cy.elements().removeClass('map-selected map-dim');
      selection.addClass('map-selected');
      if (kind) cy.elements().difference(matching.union(selection)).addClass('map-dim');
      if (selection.length) cy.elements().difference(nearby).addClass('map-dim');
      cy.nodes().toggleClass('map-label', false);
      const wide = !compactViewport();
      cy.nodes().filter(node => labelMode === 'all' || (labelMode === 'key'
        && (node.degree() >= 2 || (wide && node.data('kind') !== 'creator')))).addClass('map-label');
    });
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
    const hasFilters = Boolean(relation || start || end || textTerm || !undatedInput.checked || focusNode);
    cy.batch(() => {
      for (const edge of cy.edges()) {
        const data = edge.data() as MapEdge;
        const matching = data.records.filter(record => (!relation || data.kind === relation)
          && (!textTerm || record.lookup.includes(textTerm))
          && (!focusNode || data.source === focusNode || data.target === focusNode)
          && (record.date ? (!start || record.date >= start) && (!end || record.date <= end) : undatedInput.checked));
        edge.data('visibleCount', matching.length);
        edge.toggleClass('map-hidden', matching.length === 0);
        for (const record of matching) { visibleRecordIds.add(record.id); sources.add(record.url); }
      }
      const connected = cy.edges().not('.map-hidden').connectedNodes();
      cy.nodes().forEach(node => { node.toggleClass('map-hidden', hasFilters && !connected.contains(node)); });
    });
    root.querySelectorAll('[data-visible-count], [data-visible-records]').forEach(item => { item.textContent = String(visibleRecordIds.size); });
    root.querySelector('[data-visible-nodes]')!.textContent = String(cy.nodes().not('.map-hidden').length);
    root.querySelector('[data-visible-sources]')!.textContent = String(sources.size);
    root.querySelector<HTMLElement>('.map-empty-notice')!.hidden = visibleRecordIds.size > 0;
    root.querySelector<HTMLButtonElement>('[data-map-reset-focus]')!.hidden = !focusNode;
    root.querySelectorAll<HTMLButtonElement>('[data-filter-relation]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.filterRelation === relation));
    });
    updateRecordLists();
    updateHighlights();
  }

  function syncQuery(push: boolean) {
    const url = new URL(location.href);
    for (const [key, value] of [['kind', relation], ['from', fromInput.value], ['to', toInput.value],
      ['undated', undatedInput.checked ? '' : '0'], ['focus', focusNode]]) {
      if (value) url.searchParams.set(key, value); else url.searchParams.delete(key);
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
    textTerm = normalized(value('q'));
    fromInput.value = value('from');
    toInput.value = value('to');
    undatedInput.checked = value('undated') !== '0';
    focusNode = value('focus');
    applyFilters();
    syncQuery(false);
  }

  function showSelection(key: string, reveal: boolean) {
    const panel = panels.get(key);
    selectedKey = panel ? key : '';
    inspector.hidden = !panel;
    overview.hidden = Boolean(panel);
    inspector.replaceChildren();
    if (panel) inspector.append(close.content.cloneNode(true), panel.content.cloneNode(true));
    const outside = inspector.querySelector<HTMLElement>('[data-selection-outside]');
    if (outside) outside.hidden = selectedKey.startsWith('record=')
      ? visibleRecordIds.has(selectedKey.slice('record='.length)) : !selectedElement().hasClass('map-hidden');
    updateRecordLists();
    updateHighlights();
    if (reveal) {
      (panel ? inspector : overview).querySelector<HTMLElement>('.inspector-title')?.focus({ preventScroll: true });
      if (panel && window.matchMedia('(max-width: 760px)').matches) inspector.scrollIntoView({ block: 'start' });
    }
  }

  function select(key: string, reveal = true) {
    const hash = key ? `#${key}` : location.pathname + location.search;
    if (location.hash !== (key ? hash : '')) history.pushState(null, '', hash);
    showSelection(key, reveal);
  }

  function searchChoices() {
    const term = search.value.normalize('NFKC').toLowerCase().trim().replace(/^@/, '').replace(/[ʻ‘’ʼ`]/g, "'");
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

  search.addEventListener('input', searchChoices);
  search.addEventListener('focus', searchChoices);
  search.form?.addEventListener('focusout', event => {
    if (!search.form?.contains(event.relatedTarget as Node)) { suggestions.hidden = true; search.setAttribute('aria-expanded', 'false'); }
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
    if (active) { active.setAttribute('aria-selected', 'true'); search.setAttribute('aria-activedescendant', active.id); }
  });
  search.form?.addEventListener('submit', event => {
    const first = suggestions.querySelector<HTMLAnchorElement>('a[aria-selected=true]')
      ?? suggestions.querySelector<HTMLAnchorElement>('li:not([hidden]) a');
    if (suggestions.hidden || !first) return;
    event.preventDefault();
    first.click();
  });
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !event.altKey && !event.ctrlKey && !event.metaKey
        && !document.activeElement?.matches('input, textarea, [contenteditable]')) {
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
    if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const focusControl = event.target.closest<HTMLButtonElement>('[data-map-focus]');
    if (focusControl) {
      focusNode = focusNode === focusControl.dataset.mapFocus ? '' : focusControl.dataset.mapFocus ?? '';
      applyFilters(); syncQuery(true); fit();
      return;
    }
    const item = event.target.closest<HTMLElement>('[data-map-select]');
    if (!item) return;
    event.preventDefault();
    if (suggestions.contains(item)) {
      search.value = '';
      suggestions.hidden = true;
      search.setAttribute('aria-expanded', 'false');
      cy.center(cy.getElementById(item.dataset.mapSelect!.slice('node='.length)));
    }
    select(item.dataset.mapSelect ?? '');
  });
  document.querySelectorAll<HTMLAnchorElement>('.map-locales a').forEach(link => {
    link.addEventListener('click', () => { link.hash = location.hash; });
  });
  window.addEventListener('popstate', () => { readQuery(); showSelection(location.hash.slice(1), false); });
  window.addEventListener('hashchange', () => showSelection(location.hash.slice(1), false));

  cy.on('tap', 'node, edge', event => {
    const id = String(event.target.id());
    if (event.target.isNode()) return select(`node=${id}`);
    const records = (event.target.data('records') as Observation[]).filter(record => visibleRecordIds.has(record.id));
    select(records.length === 1 ? `record=${records[0].id}` : `connection=${id}`);
  });
  cy.on('tap', event => { if (event.target === cy && selectedKey) select(''); });
  cy.on('mouseover', 'node, edge', event => { event.target.addClass('map-hover'); canvas.classList.add('map-hovering'); });
  cy.on('mouseout', 'node, edge', event => { event.target.removeClass('map-hover'); canvas.classList.remove('map-hovering'); });
  cy.on('zoom', updateScale);
  new ResizeObserver(() => cy.resize()).observe(canvas);

  wireButtons(root, 'filter-relation', value => { select('', false); relation = value; applyFilters(); syncQuery(true); });
  wireButtons(root, 'filter-kind', value => { kind = kind === value ? '' : value; updateHighlights(); return kind; });
  wireButtons(root, 'map-labels', value => { labelMode = value; updateHighlights(); });
  wireButtons(root, 'map-layout', renderLayout);
  root.querySelector('[data-map-dates]')?.addEventListener('change', () => {
    toInput.min = fromInput.value;
    if (!toInput.reportValidity()) return;
    select('', false); applyFilters(); syncQuery(true);
  });
  root.querySelector('[data-map-dates]')?.addEventListener('submit', event => event.preventDefault());
  root.querySelector('[data-map-reset-focus]')?.addEventListener('click', () => {
    focusNode = ''; applyFilters(); syncQuery(true); fit();
  });
  root.querySelectorAll<HTMLButtonElement>('[data-map-zoom]').forEach(button => {
    button.addEventListener('click', () => {
      if (button.dataset.mapZoom === 'fit') return fit();
      zoom(cy, button.dataset.mapZoom === 'in' ? 1.24 : 0.8);
    });
  });
  readQuery();
  renderLayout('network');
  showSelection(location.hash.slice(1), false);
  updateScale();
  root.dataset.mapReady = 'true';
}

function wireButtons(root: HTMLElement, attribute: string, change: (value: string) => string | void) {
  const buttons = root.querySelectorAll<HTMLButtonElement>(`[data-${attribute}]`);
  for (const button of buttons) {
    button.addEventListener('click', () => {
      const value = button.getAttribute(`data-${attribute}`) ?? '';
      const active = change(value) ?? value;
      buttons.forEach(item => item.setAttribute('aria-pressed', String(item.getAttribute(`data-${attribute}`) === active)));
    });
  }
}

function zoom(cy: Core, factor: number) {
  const level = Math.min(cy.maxZoom(), Math.max(cy.minZoom(), cy.zoom() * factor));
  cy.zoom({ level, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
}
