import type { ElementDefinition } from 'cytoscape';

type EgoNode = { id: string; label: string; kind: string; focus: boolean; url: string };
type EgoEdge = { id: string; source: string; target: string; kind: string; label: string; url: string };

const NODE_COLORS: Record<string, string> = {
  creator: '#1B436E',
  brand: '#8F6214',
  company: '#8F6214',
  organization: '#8F6214',
  learning_center: '#1F5E3B',
  it_course: '#1F5E3B',
  educator: '#1F5E3B',
  media: '#6D4C7D',
  event: '#6D4C7D',
  agency: '#4E5D6C',
  promo_network: '#4E5D6C',
  investigated: '#B53D24',
};

export async function mountEgoMap(container: HTMLElement) {
  const scriptId = container.dataset.egoMap;
  const raw = scriptId ? document.getElementById(scriptId)?.textContent : null;
  if (!raw) return;
  const data: { nodes: EgoNode[]; edges: EgoEdge[] } = JSON.parse(raw);
  if (!data.nodes.length) return;

  const { default: cytoscape } = await import('cytoscape');
  const elements: ElementDefinition[] = [
    ...data.nodes.map(node => ({
      data: { ...node, color: NODE_COLORS[node.kind] ?? '#5C584F' },
    })),
    ...data.edges.map(edge => ({ data: edge })),
  ];

  const cy = cytoscape({
    container,
    elements,
    layout: {
      name: 'concentric',
      animate: false,
      fit: true,
      padding: 42,
      minNodeSpacing: 46,
      concentric: node => (node.data('focus') ? 100 : 10),
      levelWidth: () => 50,
    },
    minZoom: 0.4,
    maxZoom: 2.2,
    wheelSensitivity: 0.2,
    style: [
      {
        selector: 'node',
        style: {
          'label': 'data(label)',
          'background-color': 'data(color)',
          'border-width': 2,
          'border-color': '#FFFDF9',
          'width': 24,
          'height': 24,
          'font-family': '"IBM Plex Sans", -apple-system, BlinkMacSystemFont, sans-serif',
          'font-size': 12,
          'font-weight': 600,
          'color': '#161614',
          'text-valign': 'bottom',
          'text-margin-y': 7,
          'text-wrap': 'wrap',
          'text-max-width': '130px',
          'text-background-color': '#F6F3EC',
          'text-background-opacity': 0.92,
          'text-background-padding': '3px',
        },
      },
      {
        selector: 'node[?focus]',
        style: {
          'width': 36,
          'height': 36,
          'border-width': 3,
          'border-color': '#161614',
          'font-weight': 700,
          'font-size': 13,
        },
      },
      {
        selector: 'edge',
        style: {
          'curve-style': 'bezier',
          'line-color': '#A8A092',
          'target-arrow-color': '#5C584F',
          'target-arrow-shape': 'triangle',
          'arrow-scale': 0.75,
          'width': 1.5,
          'label': 'data(label)',
          'font-family': '"IBM Plex Mono", Consolas, monospace',
          'font-size': 9.5,
          'color': '#5C584F',
          'text-background-color': '#F6F3EC',
          'text-background-opacity': 0.94,
          'text-background-padding': '2px',
          'text-rotation': 'autorotate',
        },
      },
    ],
  });

  cy.on('tap', 'node, edge', event => {
    const url = event.target.data('url') as string | undefined;
    if (url) location.assign(url);
  });
}
