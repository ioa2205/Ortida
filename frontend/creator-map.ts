import type { Core, ElementDefinition, StylesheetJson } from 'cytoscape';

type MapNode = { id: string; label: string; kind: string; degree: number };
type MapEdge = { id: string; source: string; target: string; kind: string };
type MapData = { nodes: MapNode[]; edges: MapEdge[] };

const nodeColors: Record<string, string> = {
  creator: '#7bd5df', brand: '#d9ed76', event: '#b7a1f5', media: '#efa77f', agency: '#8da9fb',
};
const edgeColors: Record<string, string> = {
  promotion: '#b9d77a', campaign: '#e7ed90', collaboration: '#b2c773',
  credit: '#e5a07d', award: '#a48fd8', contact: '#8da9fb',
};

const styles: StylesheetJson = [
  { selector: 'node', style: {
    'background-color': 'data(color)', 'width': 'mapData(degree, 0, 10, 12, 37)', 'height': 'mapData(degree, 0, 10, 12, 37)',
    'underlay-color': 'data(color)', 'underlay-shape': 'ellipse', 'underlay-opacity': 0.14, 'underlay-padding': 5,
    'font-size': 13, 'font-weight': 600, 'color': '#f2f1ec', 'text-margin-y': 8, 'text-valign': 'bottom',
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
    'curve-style': 'unbundled-bezier', 'control-point-distances': 19, 'control-point-weights': 0.52,
    'line-color': 'data(color)', 'target-arrow-color': 'data(color)', 'target-arrow-shape': 'triangle',
    'arrow-scale': 0.72, 'width': 1.55, 'opacity': 0.65,
  } },
  { selector: 'edge[kind = "award"]', style: { 'line-style': 'dashed', 'line-dash-pattern': [4, 4] } },
  { selector: 'edge.map-hover, edge.map-selected', style: { 'width': 2.8, 'opacity': 1, 'z-index': 8 } },
  { selector: '.map-dim', style: { 'opacity': 0.13 } },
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
    ...graph.edges.map(edge => ({ data: { ...edge, color: edgeColors[edge.kind] } })),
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

  const compactViewport = () => canvas.clientWidth < 500;
  const fit = () => {
    const compact = compactViewport();
    cy.fit(undefined, compact ? 24 : 55);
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

  function updateHighlights() {
    const recordSelected = selectedKey.startsWith('record=');
    const id = selectedKey.slice(selectedKey.indexOf('=') + 1);
    const selection = cy.getElementById(recordSelected ? `record-${id}` : id);
    const nearby = !recordSelected ? selection.closedNeighborhood()
      : selection.union(selection.connectedNodes());
    const matchingEdges = cy.edges().filter(edge => (!relation || edge.data('kind') === relation)
      && (!kind || edge.source().data('kind') === kind || edge.target().data('kind') === kind));
    const matching = matchingEdges.union(matchingEdges.connectedNodes());
    if (!relation && kind) matching.merge(cy.nodes().filter(node => node.data('kind') === kind));
    cy.batch(() => {
      cy.elements().removeClass('map-selected map-dim');
      selection.addClass('map-selected');
      if (relation || kind) cy.elements().difference(matching.union(selection)).addClass('map-dim');
      if (selection.length) cy.elements().difference(nearby).addClass('map-dim');
      cy.nodes().toggleClass('map-label', false);
      const wide = !compactViewport();
      cy.nodes().filter(node => labelMode === 'all' || (labelMode === 'key'
        && (node.degree() >= 2 || (wide && node.data('kind') !== 'creator')))).addClass('map-label');
    });
  }

  function showSelection(key: string, reveal: boolean) {
    const panel = panels.get(key);
    selectedKey = panel ? key : '';
    inspector.hidden = !panel;
    overview.hidden = Boolean(panel);
    inspector.replaceChildren();
    if (panel) inspector.append(close.content.cloneNode(true), panel.content.cloneNode(true));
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
  }

  search.addEventListener('input', searchChoices);
  search.addEventListener('focus', searchChoices);
  search.form?.addEventListener('focusout', event => {
    if (!search.form?.contains(event.relatedTarget as Node)) suggestions.hidden = true;
  });
  search.form?.addEventListener('submit', event => {
    const first = suggestions.querySelector<HTMLAnchorElement>('li:not([hidden]) a');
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
      search.focus();
      suggestions.hidden = true;
    } else if (event.key === 'Escape' && selectedKey) {
      select('');
    }
  });

  document.addEventListener('click', event => {
    if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const item = event.target.closest<HTMLElement>('[data-map-select]');
    if (!item) return;
    event.preventDefault();
    if (suggestions.contains(item)) {
      search.value = '';
      suggestions.hidden = true;
      cy.center(cy.getElementById(item.dataset.mapSelect!.slice('node='.length)));
    }
    select(item.dataset.mapSelect ?? '');
  });
  document.querySelectorAll<HTMLAnchorElement>('.map-locales a').forEach(link => {
    link.addEventListener('click', () => { link.hash = location.hash; });
  });
  window.addEventListener('popstate', () => showSelection(location.hash.slice(1), false));
  window.addEventListener('hashchange', () => showSelection(location.hash.slice(1), false));

  cy.on('tap', 'node, edge', event => {
    const id = String(event.target.id());
    select(event.target.isNode() ? `node=${id}` : `record=${id.slice('record-'.length)}`);
  });
  cy.on('tap', event => { if (event.target === cy && selectedKey) select(''); });
  cy.on('mouseover', 'node, edge', event => { event.target.addClass('map-hover'); canvas.classList.add('map-hovering'); });
  cy.on('mouseout', 'node, edge', event => { event.target.removeClass('map-hover'); canvas.classList.remove('map-hovering'); });
  cy.on('zoom', updateScale);
  new ResizeObserver(() => cy.resize()).observe(canvas);

  wireButtons(root, 'filter-relation', value => { relation = value; updateHighlights(); });
  wireButtons(root, 'filter-kind', value => { kind = kind === value ? '' : value; updateHighlights(); return kind; });
  wireButtons(root, 'map-labels', value => { labelMode = value; updateHighlights(); });
  wireButtons(root, 'map-layout', renderLayout);
  root.querySelectorAll<HTMLButtonElement>('[data-map-zoom]').forEach(button => {
    button.addEventListener('click', () => {
      if (button.dataset.mapZoom === 'fit') return fit();
      zoom(cy, button.dataset.mapZoom === 'in' ? 1.24 : 0.8);
    });
  });
  updateHighlights();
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
