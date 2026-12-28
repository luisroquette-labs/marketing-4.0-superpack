"""The graph panel must follow the network selection, never the hovered node."""
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GRAPH = REPO_ROOT / "assets/grafo-marketing-4.0.html"

HARNESS = r"""
const assert = require('node:assert');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');

const makeElement = () => ({
  style: {}, dataset: {}, listeners: {}, innerHTML: '', classList: { add() {}, remove() {} },
  addEventListener(type, listener) { (this.listeners[type] ??= []).push(listener); },
  fire(type, event = {}) { (this.listeners[type] ?? []).forEach(listener => listener(event)); },
  appendChild() {}, prepend() {}, contains: () => false,
});
const elements = {};
const document = Object.assign(makeElement(), {
  getElementById: id => elements[id] ??= makeElement(),
  createElement: makeElement,
  querySelectorAll: () => [],
});

let network;
class Network {
  constructor() { network = this; this.handlers = {}; this.selected = []; }
  on(type, handler) { (this.handlers[type] ??= []).push(handler); }
  once() {}
  focus() {}
  getConnectedNodes() { return []; }
  getSelectedNodes() { return this.selected; }
  selectNodes(ids) { this.selected = ids; }
  emit(type, event) { (this.handlers[type] ?? []).forEach(handler => handler(event)); }
}
class DataSet {
  constructor(items) { this.items = new Map(items.map(item => [item.id, item])); }
  get(id) { return this.items.get(id); }
  update() {}
}
const sandbox = { document, vis: { Network, DataSet } };
vm.runInNewContext(source + '\n;globalThis.nodes = RAW_NODES; globalThis.escapeText = esc;', sandbox);

const [first, second, third] = sandbox.nodes;
const graph = elements.graph;
const panel = () => elements['info-content'].innerHTML;
const shows = node => panel().includes(`<b>${sandbox.escapeText(node.label)}</b>`);
const isEmpty = () => panel().includes('Click a node to inspect it');
const click = ids => {
  network.selected = ids;
  network.emit('click', { nodes: ids });
  graph.fire('click');
};

network.emit('hoverNode', { node: first.id });
click([first.id]);
assert(shows(first), 'click on a node shows it');

click([second.id]);
assert(shows(second), 'a stale hover must not replace the clicked node');
assert.deepEqual([...network.selected], [second.id], 'a stale hover must not change the selection');

click([]);
assert(isEmpty(), 'click on empty space clears the panel even with a stale hover');
assert.deepEqual([...network.selected], [], 'click on empty space keeps nothing selected');

network.emit('blurNode', {});
network.selected = [first.id];
network.emit('dragStart', { nodes: [first.id] });
network.emit('dragEnd', { nodes: [first.id] });
assert(shows(first), 'a click that moves a few pixels becomes a drag and still shows the node');

network.emit('dragEnd', { nodes: [] });
assert(shows(first), 'dragging the background keeps the selected node on the panel');

const link = { dataset: { nid: third.id }, closest: () => link };
document.fire('click', { target: link });
assert(shows(third), 'a neighbor link shows the neighbor');
assert.deepEqual([...network.selected], [third.id], 'a neighbor link selects the neighbor');
"""


def test_panel_and_selection_always_agree():
    html = GRAPH.read_text(encoding="utf-8")
    script = re.search(r"<script>\n(const RAW_NODES = .*?)</script>", html, re.DOTALL).group(1)
    result = subprocess.run(["node", "-e", HARNESS], input=script,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
