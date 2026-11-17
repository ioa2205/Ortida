import './styles.css';
import './creator-map.css';
import './workspace.css';
import { trackEvent } from './analytics';

document.documentElement.classList.add('has-js');
document.querySelector<HTMLElement>('[data-error-summary]')?.focus();
document.addEventListener('keydown', event => {
  if (event.key === '/' && !event.altKey && !event.ctrlKey && !event.metaKey
      && !document.activeElement?.matches('input, textarea, [contenteditable]')) {
    const input = document.querySelector<HTMLInputElement>('[data-global-search]');
    if (input) { event.preventDefault(); input.focus(); }
  }
});

document.querySelectorAll<HTMLButtonElement>('[data-toggle-filters]').forEach(button => {
  button.addEventListener('click', () => {
    const panel = document.getElementById('filters');
    const expanded = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', String(!expanded));
    panel?.classList.toggle('is-open', !expanded);
  });
});

document.addEventListener('click', event => {
  if (!(event.target instanceof Element)) return;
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

const creatorMap = document.querySelector<HTMLElement>('[data-creator-map]');
if (creatorMap) void import('./creator-map').then(({ mountCreatorMap }) => mountCreatorMap(creatorMap));

const reviewQueue = document.querySelector<HTMLElement>('[data-review-queue]');
if (reviewQueue) void import('./admin-review').then(({ mountReviewQueue }) => mountReviewQueue(reviewQueue));

const network = document.getElementById('network');
const graphScript = document.getElementById('graph-data');
if (network && graphScript?.textContent) {
  type Node = { data: { id: string; label: string; kind: string; focus: boolean } };
  type Edge = { data: { id: string; source: string; target: string; label: string; record_ids: string[] } };
  const graph: { nodes: Node[]; edges: Edge[] } = JSON.parse(graphScript.textContent);
  void import('cytoscape').then(({ default: cytoscape }) => {
    const cy = cytoscape({
      container: network,
      elements: [...graph.nodes, ...graph.edges],
      layout: { name: 'circle', animate: false, padding: 50 },
      minZoom: 0.25, maxZoom: 3, wheelSensitivity: 0.15,
      style: [
        { selector: 'node', style: { 'label': 'data(label)', 'background-color': '#ffffff', 'border-width': 2, 'border-color': '#627d7b', 'color': '#172b35', 'font-size': 14, 'text-valign': 'bottom', 'text-margin-y': 12, 'text-wrap': 'wrap', 'text-max-width': '140px', 'width': 36, 'height': 36 } },
        { selector: 'node[?focus]', style: { 'background-color': '#006b61', 'border-width': 3, 'border-color': '#006b61' } },
        { selector: 'node[kind="person"]', style: { shape: 'ellipse' } },
        { selector: 'node[kind="brand"]', style: { shape: 'round-rectangle' } },
        { selector: 'node[kind="product"]', style: { shape: 'hexagon' } },
        { selector: 'node[kind="organization"]', style: { shape: 'rectangle' } },
        { selector: 'edge', style: { 'target-arrow-shape': 'triangle', 'curve-style': 'bezier', 'line-color': '#9baeb0', 'target-arrow-color': '#627d7b', 'width': 1.5, 'label': 'data(label)', 'font-size': 14, 'color': '#52616b', 'text-background-color': '#f6f7f5', 'text-background-opacity': 1, 'text-background-padding': '4px', 'text-rotation': 'autorotate' } },
      ],
    });
    const locale = document.documentElement.dataset.locale ?? 'en';
    cy.on('tap', 'node', event => { location.assign(`/${locale}/entities/${String(event.target.id())}`); });
    cy.on('tap', 'edge', event => {
      const id = (event.target.data('record_ids') as string[])[0];
      if (id) location.assign(`/${locale}/records/${id}`);
    });
    document.querySelectorAll<HTMLButtonElement>('[data-graph]').forEach(button => {
      button.addEventListener('click', () => {
        if (button.dataset.graph === 'fit') cy.fit(undefined, 50);
        else cy.zoom({ level: Math.min(3, Math.max(0.25, cy.zoom() * (button.dataset.graph === 'in' ? 1.25 : 0.8))), renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
      });
    });
  }).catch(() => { network.hidden = true; });
}
