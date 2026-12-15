/**
 * Visualizer for Binary Max-Heap states.
 * Renders array-backed Priority Queue items with root highlights,
 * array indices, and participant amounts.
 */

class HeapVisualizer {
  constructor(creditorsContainerId, debtorsContainerId) {
    this.creditorsEl = document.getElementById(creditorsContainerId);
    this.debtorsEl = document.getElementById(debtorsContainerId);
    this.currencySymbol = '$';
  }

  setCurrencySymbol(sym) {
    this.currencySymbol = sym || '$';
  }

  update(creditorsHeapList, debtorsHeapList, selectedCreditor = null, selectedDebtor = null) {
    this.renderHeap(this.creditorsEl, creditorsHeapList || [], 'creditor', selectedCreditor);
    this.renderHeap(this.debtorsEl, debtorsHeapList || [], 'debtor', selectedDebtor);
  }

  renderHeap(container, heapList, type, selectedName) {
    if (!container) return;

    if (!heapList || heapList.length === 0) {
      container.innerHTML = `
        <div style="font-size: 12px; color: var(--text-muted); font-style: italic; padding: 10px 4px;">
          Heap empty (all ${type}s settled)
        </div>
      `;
      return;
    }

    const html = heapList.map((node, idx) => {
      const isRoot = idx === 0;
      const isSelected = selectedName && node.name === selectedName;
      const borderStyle = isSelected
        ? 'border-color: var(--accent); background-color: var(--accent-soft); transform: scale(1.04);'
        : (isRoot ? 'border-color: var(--warning); background-color: var(--warning-soft);' : '');

      const amountColor = type === 'creditor' ? 'var(--creditor)' : 'var(--debtor)';
      const rootBadge = isRoot
        ? '<span style="font-size: 9px; background: #d97706; color: #fff; padding: 1px 5px; border-radius: 3px; font-weight: 700;">ROOT</span>'
        : '';

      return `
        <div class="heap-node-pill ${isRoot ? 'is-root' : ''}" style="${borderStyle}">
          <div style="display: flex; align-items: center; justify-content: space-between; gap: 4px; margin-bottom: 3px;">
            <span style="font-size: 10px; color: var(--text-muted); font-family: var(--font-mono);">[${idx}]</span>
            ${rootBadge}
          </div>
          <div class="node-val" style="color: ${amountColor};">
            ${this.currencySymbol || '$'}${Number(node.amount).toFixed(2)}
          </div>
          <div class="node-name">${node.name}</div>
        </div>
      `;
    }).join('');

    container.innerHTML = html;
  }
}
