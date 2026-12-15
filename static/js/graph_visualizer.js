/**
 * Interactive Graph Visualizer using HTML5 Canvas.
 * Supports zoom, pan, node dragging, click-to-inspect node/edge details,
 * curved directed edges, and step-by-step settlement highlighting.
 */

class GraphVisualizer {
  constructor(canvasId, callbacks = {}) {
    this.canvas = document.getElementById(canvasId);
    if (!this.canvas) return;
    this.ctx = this.canvas.getContext('2d');

    this.nodes = [];
    this.links = [];
    this.nodeMap = new Map();

    this.activeStepHighlight = null; // { debtor, creditor, amount }
    this.selectedNodeId = null;
    this.selectedLinkId = null;
    this.mode = 'original';
    this.currencySymbol = '$';

    this.onNodeSelect = callbacks.onNodeSelect || null;
    this.onEdgeSelect = callbacks.onEdgeSelect || null;

    // Camera / Pan & Zoom
    this.scale = 1.0;
    this.pan = { x: 0, y: 0 };

    // Interaction State
    this.isDraggingNode = false;
    this.isPanning = false;
    this.draggedNode = null;
    this.dragStart = { x: 0, y: 0 };
    this.hasMovedDuringDrag = false;
    this.hasCustomPositions = false;

    this.width = this.canvas.clientWidth || 800;
    this.height = this.canvas.clientHeight || 500;

    this.initEvents();
    this.resize();
    window.addEventListener('resize', () => this.resize());

    this.animate = this.animate.bind(this);
    requestAnimationFrame(this.animate);
  }

  resize() {
    const dpr = window.devicePixelRatio || 1;
    const rect = this.canvas.parentElement.getBoundingClientRect();
    this.width = rect.width || 800;
    this.height = rect.height || 500;

    this.canvas.width = this.width * dpr;
    this.canvas.height = this.height * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    if (this.nodes.length > 0 && !this.hasCustomPositions) {
      this.layoutNodesCircular();
    }
  }

  setData(graphData, mode = 'original') {
    this.mode = mode;
    const existingPos = new Map();
    this.nodes.forEach(n => existingPos.set(n.id, { x: n.x, y: n.y }));

    this.nodes = (graphData.nodes || []).map(n => {
      const prev = existingPos.get(n.id);
      return {
        id: n.id,
        label: n.label,
        net_balance: n.net_balance,
        group: n.group,
        radius: 26,
        x: prev ? prev.x : 0,
        y: prev ? prev.y : 0
      };
    });

    this.nodeMap.clear();
    this.nodes.forEach(n => this.nodeMap.set(n.id, n));

    this.links = (graphData.links || []).map(l => ({
      id: l.id,
      source: l.source,
      target: l.target,
      amount: l.amount,
      step_number: l.step_number
    }));

    if (this.nodes.length > 0 && (!existingPos.size || existingPos.size !== this.nodes.length)) {
      this.layoutNodesCircular();
      this.hasCustomPositions = true;
    }

    if (this.selectedNodeId && !this.nodeMap.has(this.selectedNodeId)) {
      this.selectedNodeId = null;
    }
  }

  layoutNodesCircular() {
    const centerX = this.width / 2;
    const centerY = this.height / 2;
    const count = this.nodes.length;
    if (count === 0) return;

    const radius = Math.min(this.width, this.height) * 0.34;
    const angleStep = (2 * Math.PI) / count;

    this.nodes.forEach((node, i) => {
      const angle = i * angleStep - Math.PI / 2;
      node.x = centerX + radius * Math.cos(angle);
      node.y = centerY + radius * Math.sin(angle);
    });
  }

  zoomIn() {
    this.scale = Math.min(2.4, this.scale * 1.15);
  }

  zoomOut() {
    this.scale = Math.max(0.5, this.scale / 1.15);
  }

  resetView() {
    this.scale = 1.0;
    this.pan = { x: 0, y: 0 };
    this.layoutNodesCircular();
  }

  setHighlight(debtor, creditor, amount) {
    this.activeStepHighlight = { debtor, creditor, amount };
  }

  clearHighlight() {
    this.activeStepHighlight = null;
  }

  _screenToWorld(sx, sy) {
    const cx = this.width / 2;
    const cy = this.height / 2;
    return {
      x: (sx - cx - this.pan.x) / this.scale + cx,
      y: (sy - cy - this.pan.y) / this.scale + cy
    };
  }

  _getCanvasPos(e) {
    const rect = this.canvas.getBoundingClientRect();
    return {
      x: e.clientX - rect.left,
      y: e.clientY - rect.top
    };
  }

  _findEdgeAt(worldPos) {
    for (const link of this.links) {
      const src = this.nodeMap.get(link.source);
      const tgt = this.nodeMap.get(link.target);
      if (!src || !tgt) continue;
      const dx = tgt.x - src.x;
      const dy = tgt.y - src.y;
      const curvature = 0.18;
      const midX = (src.x + tgt.x) / 2 - dy * curvature;
      const midY = (src.y + tgt.y) / 2 + dx * curvature;
      const labelX = (src.x + 2 * midX + tgt.x) / 4;
      const labelY = (src.y + 2 * midY + tgt.y) / 4;
      const dist = Math.hypot(worldPos.x - labelX, worldPos.y - labelY);
      if (dist <= 28) return link;
    }
    return null;
  }

  initEvents() {
    this.canvas.addEventListener('mousedown', (e) => {
      const screen = this._getCanvasPos(e);
      const world = this._screenToWorld(screen.x, screen.y);
      this.hasMovedDuringDrag = false;
      this.dragStart = screen;

      for (let i = this.nodes.length - 1; i >= 0; i--) {
        const node = this.nodes[i];
        const dist = Math.hypot(world.x - node.x, world.y - node.y);
        if (dist <= node.radius + 6) {
          this.isDraggingNode = true;
          this.draggedNode = node;
          return;
        }
      }

      this.isPanning = true;
    });

    window.addEventListener('mousemove', (e) => {
      if (!this.isDraggingNode && !this.isPanning) return;
      const screen = this._getCanvasPos(e);
      if (Math.hypot(screen.x - this.dragStart.x, screen.y - this.dragStart.y) > 4) {
        this.hasMovedDuringDrag = true;
      }

      if (this.isDraggingNode && this.draggedNode) {
        const world = this._screenToWorld(screen.x, screen.y);
        this.draggedNode.x = world.x;
        this.draggedNode.y = world.y;
      } else if (this.isPanning) {
        this.pan.x += screen.x - this.dragStart.x;
        this.pan.y += screen.y - this.dragStart.y;
        this.dragStart = screen;
      }
    });

    window.addEventListener('mouseup', (e) => {
      if ((this.isDraggingNode || this.isPanning) && !this.hasMovedDuringDrag) {
        const screen = this._getCanvasPos(e);
        const world = this._screenToWorld(screen.x, screen.y);
        if (this.draggedNode) {
          this.selectedNodeId = this.selectedNodeId === this.draggedNode.id ? null : this.draggedNode.id;
          this.selectedLinkId = null;
          if (this.onNodeSelect) this.onNodeSelect(this.selectedNodeId);
        } else {
          const hitLink = this._findEdgeAt(world);
          if (hitLink) {
            this.selectedLinkId = hitLink.id;
            this.selectedNodeId = null;
            if (this.onEdgeSelect) this.onEdgeSelect(hitLink);
          } else if (screen.x >= 0 && screen.x <= this.width && screen.y >= 0 && screen.y <= this.height) {
            this.selectedNodeId = null;
            this.selectedLinkId = null;
            if (this.onNodeSelect) this.onNodeSelect(null);
          }
        }
      }
      this.isDraggingNode = false;
      this.isPanning = false;
      this.draggedNode = null;
    });

    this.canvas.addEventListener('wheel', (e) => {
      e.preventDefault();
      if (e.deltaY < 0) this.zoomIn();
      else this.zoomOut();
    }, { passive: false });
  }

  animate() {
    this.render();
    requestAnimationFrame(this.animate);
  }

  render() {
    const ctx = this.ctx;
    const isLight = document.body.classList.contains('light-theme');
    ctx.clearRect(0, 0, this.width, this.height);

    if (this.nodes.length === 0) {
      ctx.fillStyle = isLight ? '#64748b' : '#94a3b8';
      ctx.font = '14px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('No participants or debts to visualize yet.', this.width / 2, this.height / 2);
      return;
    }

    ctx.save();
    const cx = this.width / 2;
    const cy = this.height / 2;
    ctx.translate(cx + this.pan.x, cy + this.pan.y);
    ctx.scale(this.scale, this.scale);
    ctx.translate(-cx, -cy);

    // Draw Links
    this.links.forEach(link => {
      const srcNode = this.nodeMap.get(link.source);
      const tgtNode = this.nodeMap.get(link.target);
      if (!srcNode || !tgtNode) return;

      const isStepHighlight = this.activeStepHighlight &&
        ((this.activeStepHighlight.debtor === link.source && this.activeStepHighlight.creditor === link.target) ||
          (this.activeStepHighlight.debtor === link.target && this.activeStepHighlight.creditor === link.source));

      const isNodeRelated = this.selectedNodeId &&
        (link.source === this.selectedNodeId || link.target === this.selectedNodeId);

      const isEdgeSelected = this.selectedLinkId === link.id;
      const dimmed = (this.selectedNodeId && !isNodeRelated) || (this.selectedLinkId && !isEdgeSelected);

      this.drawCurvedLink(ctx, srcNode, tgtNode, link.amount, isStepHighlight || isNodeRelated || isEdgeSelected, dimmed, isLight);
    });

    // Draw active step virtual link if needed
    if (this.activeStepHighlight) {
      const srcNode = this.nodeMap.get(this.activeStepHighlight.debtor);
      const tgtNode = this.nodeMap.get(this.activeStepHighlight.creditor);
      if (srcNode && tgtNode) {
        this.drawCurvedLink(ctx, srcNode, tgtNode, this.activeStepHighlight.amount, true, false, isLight);
      }
    }

    // Draw Nodes
    this.nodes.forEach(node => {
      const isStepHighlight = this.activeStepHighlight &&
        (this.activeStepHighlight.debtor === node.id || this.activeStepHighlight.creditor === node.id);
      const isSelected = this.selectedNodeId === node.id;
      this.drawNode(ctx, node, isStepHighlight || isSelected, isSelected, isLight);
    });

    ctx.restore();
  }

  drawCurvedLink(ctx, src, tgt, amount, isHighlighted, dimmed, isLight) {
    const dx = tgt.x - src.x;
    const dy = tgt.y - src.y;
    const dist = Math.hypot(dx, dy);
    if (dist === 0) return;

    const curvature = 0.18;
    const midX = (src.x + tgt.x) / 2 - dy * curvature;
    const midY = (src.y + tgt.y) / 2 + dx * curvature;

    ctx.save();
    ctx.globalAlpha = dimmed ? 0.22 : 1.0;
    ctx.beginPath();
    ctx.moveTo(src.x, src.y);
    ctx.quadraticCurveTo(midX, midY, tgt.x, tgt.y);

    if (isHighlighted) {
      ctx.strokeStyle = '#6366f1';
      ctx.lineWidth = 3.2;
      ctx.shadowColor = 'rgba(99, 102, 241, 0.55)';
      ctx.shadowBlur = 10;
    } else {
      ctx.strokeStyle = isLight ? 'rgba(100, 116, 139, 0.45)' : 'rgba(148, 163, 184, 0.35)';
      ctx.lineWidth = 1.8;
    }
    ctx.stroke();
    ctx.restore();

    // Arrowhead near target perimeter
    const t = 0.83;
    const ax = (1 - t) * (1 - t) * src.x + 2 * (1 - t) * t * midX + t * t * tgt.x;
    const ay = (1 - t) * (1 - t) * src.y + 2 * (1 - t) * t * midY + t * t * tgt.y;
    const angle = Math.atan2(tgt.y - ay, tgt.x - ax);

    ctx.save();
    ctx.globalAlpha = dimmed ? 0.22 : 1.0;
    ctx.translate(ax, ay);
    ctx.rotate(angle);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(-10, -5);
    ctx.lineTo(-10, 5);
    ctx.closePath();
    ctx.fillStyle = isHighlighted ? '#6366f1' : (isLight ? '#64748b' : '#94a3b8');
    ctx.fill();
    ctx.restore();

    // Amount Label Pill
    const labelX = (src.x + 2 * midX + tgt.x) / 4;
    const labelY = (src.y + 2 * midY + tgt.y) / 4;
    const sym = this.currencySymbol || '$';
    const labelText = `${sym}${Number(amount).toFixed(2)}`;

    ctx.save();
    ctx.globalAlpha = dimmed ? 0.3 : 1.0;
    ctx.font = '600 11px JetBrains Mono, monospace';
    const textWidth = ctx.measureText(labelText).width;
    const padX = 7;
    const padY = 4;

    ctx.fillStyle = isHighlighted ? '#312e81' : (isLight ? '#ffffff' : '#0f172a');
    ctx.strokeStyle = isHighlighted ? '#6366f1' : (isLight ? '#cbd5e1' : '#334155');
    ctx.lineWidth = 1;

    ctx.beginPath();
    ctx.roundRect(labelX - textWidth / 2 - padX, labelY - 7 - padY, textWidth + padX * 2, 14 + padY * 2, 5);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = isHighlighted ? '#e0e7ff' : (isLight ? '#0f172a' : '#e2e8f0');
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(labelText, labelX, labelY);
    ctx.restore();
  }

  drawNode(ctx, node, isHighlighted, isSelected, isLight) {
    const x = node.x;
    const y = node.y;
    const r = node.radius;

    ctx.save();

    if (isHighlighted) {
      ctx.beginPath();
      ctx.arc(x, y, r + 8, 0, Math.PI * 2);
      ctx.fillStyle = isSelected ? 'rgba(99, 102, 241, 0.28)' : 'rgba(99, 102, 241, 0.18)';
      ctx.fill();
    }

    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);

    let fillColor = isLight ? '#f1f5f9' : '#1e293b';
    let borderColor = isLight ? '#94a3b8' : '#475569';

    if (node.group === 'creditor') {
      fillColor = isLight ? '#d1fae5' : '#064e3b';
      borderColor = '#10b981';
    } else if (node.group === 'debtor') {
      fillColor = isLight ? '#ffe4e6' : '#881337';
      borderColor = '#f43f5e';
    }

    if (isHighlighted) borderColor = '#6366f1';

    ctx.fillStyle = fillColor;
    ctx.fill();
    ctx.lineWidth = isHighlighted ? 3 : 2;
    ctx.strokeStyle = borderColor;
    ctx.stroke();

    // Node Initials inside circle
    const initials = (node.label || '?')
      .split(' ')
      .map(p => p[0])
      .join('')
      .slice(0, 2)
      .toUpperCase();

    ctx.fillStyle = isLight ? '#0f172a' : '#ffffff';
    ctx.font = '700 13px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(initials, x, y);

    // Name & Balance below circle
    ctx.fillStyle = isLight ? '#0f172a' : '#f8fafc';
    ctx.font = '600 12px Inter, sans-serif';
    ctx.fillText(node.label, x, y + r + 14);

    const balVal = node.net_balance;
    const sym = this.currencySymbol || '$';
    const balSign = balVal > 0 ? `+${sym}${balVal.toFixed(2)}` : (balVal < 0 ? `-${sym}${Math.abs(balVal).toFixed(2)}` : `${sym}0.00`);

    ctx.font = '600 10px JetBrains Mono, monospace';
    ctx.fillStyle = node.group === 'creditor' ? '#10b981' : (node.group === 'debtor' ? '#f43f5e' : '#64748b');
    ctx.fillText(balSign, x, y + r + 28);

    ctx.restore();
  }
}
