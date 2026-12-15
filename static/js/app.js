/**
 * Cash Flow Minimizer - Master Application Controller
 * Manages Groups, Expenses, Multi-Payer 4-Way Splitting,
 * Debt Optimization, Canvas Graph Visualizer, and Step-by-Step Walkthrough.
 */

const API_BASE = window.location.port === '5000' ? '' : 'http://127.0.0.1:5000';

class CashFlowMasterApp {
  constructor() {
    this.currentUser = null;
    this.allUsers = [];
    this.groups = [];
    this.activeGroupId = null;
    this.activeGroup = null;
    this.activeGroupMembers = [];
    this.newGroupCustomNames = [];

    // Currency symbols map
    this.currencySymbols = {
      USD: '$',
      INR: '₹',
      EUR: '€',
      GBP: '£',
      CAD: 'C$',
      AUD: 'A$',
      JPY: '¥'
    };

    // Data cache for active group
    this.expenses = [];
    this.balanceData = null;
    this.settlements = [];
    this.optimizationResult = null;
    this.benchmarkData = null;

    // Visualization & Playback state
    this.currentStepIndex = 0;
    this.isPlaying = false;
    this.playTimer = null;
    this.playSpeedMs = 1200;
    this.graphMode = 'original'; // 'original' or 'optimized'
    this.selectedAlgo = 'greedy_heap';

    // Backend mode (Flask vs Offline Live Server fallback)
    this.useOfflineFallback = false;
    this.fallbackBackend = null;

    this.initVisualizers();
    this.bindEvents();
    this.loadInitialData();
  }

  getCurrencySymbol() {
    const code = (this.activeGroup && this.activeGroup.currency_code) || 'USD';
    return this.currencySymbols[code.toUpperCase()] || `${code} `;
  }

  fmt(amount) {
    return `${this.getCurrencySymbol()}${Number(amount || 0).toFixed(2)}`;
  }

  updateConnectionStatus(isOnline) {
    const pill = document.getElementById('connectionStatusPill');
    const text = document.getElementById('connectionStatusText');
    if (!pill || !text) return;
    if (isOnline) {
      pill.classList.remove('is-offline');
      pill.classList.add('is-online');
      text.textContent = 'Flask + SQLite Live';
    } else {
      pill.classList.remove('is-online');
      pill.classList.add('is-offline');
      text.textContent = 'Live Server Mode';
    }
  }

  showBackendInfo() {
    const title = document.getElementById('backendModalTitle');
    const body = document.getElementById('backendModalBody');
    if (!title || !body) return;
    if (!this.useOfflineFallback) {
      title.textContent = 'Connected to Python Flask + SQLite';
      body.innerHTML = `
        <p>All expenses, splits, settlements, and DSA optimization calculations are persisted to the local <strong>SQLite</strong> database via <code>app.py</code>.</p>
      `;
    } else {
      title.textContent = 'Running in Live Server Mode (Browser Engine)';
      body.innerHTML = `
        <p style="margin-bottom: 12px;">The Python Flask server on <code>127.0.0.1:5000</code> is currently not running, so the app automatically switched to the <strong>in-browser DSA &amp; localStorage engine</strong> so every feature works right away.</p>
        <p style="margin-bottom: 8px;">To connect to the persistent Python + SQLite backend, run this in your VS Code terminal:</p>
        <pre style="background: var(--bg-primary); border: 1px solid var(--border-color); padding: 10px 12px; border-radius: 6px; color: #34d399; font-family: var(--font-mono);">.venv\\Scripts\\python.exe app.py</pre>
      `;
    }
    document.getElementById('modalBackendInfo').classList.add('active');
  }

  async apiFetch(path, options = {}) {
    if (this.useOfflineFallback && this.fallbackBackend) {
      return this.fallbackBackend.handle(path, options);
    }
    try {
      const res = await fetch(`${API_BASE}${path}`, {
        credentials: 'include',
        ...options
      });
      const data = await res.json();
      this.updateConnectionStatus(true);
      return data;
    } catch (err) {
      if (!this.fallbackBackend && window.LocalFallbackBackend) {
        this.useOfflineFallback = true;
        this.fallbackBackend = new window.LocalFallbackBackend();
        this.updateConnectionStatus(false);
        this.showToast('Flask server offline — running in Live Server Browser Mode', 'warning');
        return this.fallbackBackend.handle(path, options);
      }
      throw err;
    }
  }

  initVisualizers() {
    this.graphVis = new GraphVisualizer('graphCanvas', {
      onNodeSelect: (nodeId) => this.inspectGraphNode(nodeId),
      onEdgeSelect: (edge) => this.inspectGraphEdge(edge)
    });
    this.heapVis = new HeapVisualizer('creditorsHeapSlots', 'debtorsHeapSlots');
  }

  toggleMobileSidebar(open) {
    const sidebar = document.getElementById('appSidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    if (sidebar) sidebar.classList.toggle('open', open);
    if (backdrop) backdrop.classList.toggle('open', open);
  }

  initials(name) {
    return (name || '?')
      .split(' ')
      .map(p => p[0])
      .join('')
      .slice(0, 2)
      .toUpperCase();
  }

  bindEvents() {
    // Navigation Tabs
    document.querySelectorAll('.nav-tab-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const targetTab = e.currentTarget.dataset.tab;
        this.switchTab(targetTab);
      });
    });

    // Group selector
    document.getElementById('groupSelector').addEventListener('change', (e) => {
      if (e.target.value) {
        this.selectGroup(parseInt(e.target.value));
      }
    });

    // User persona switcher
    document.getElementById('userSelector').addEventListener('change', async (e) => {
      const uid = parseInt(e.target.value);
      if (uid) {
        await this.switchUserPersona(uid);
      }
    });

    // Modals
    document.getElementById('openAddExpenseModalBtn').addEventListener('click', () => {
      this.openAddExpenseModal();
    });
    const topAddBtn = document.getElementById('topbarAddExpenseBtn');
    if (topAddBtn) {
      topAddBtn.addEventListener('click', () => this.openAddExpenseModal());
    }
    document.getElementById('openNewGroupModalBtn').addEventListener('click', () => {
      this.openNewGroupModal();
    });
    document.getElementById('openJoinGroupModalBtn').addEventListener('click', () => {
      document.getElementById('joinGroupCodeInput').value = '';
      document.getElementById('modalJoinGroup').classList.add('active');
    });
    document.getElementById('openAuthModalBtn').addEventListener('click', () => {
      this.openAuthModal();
    });

    // Quick add member & copy invite code
    document.getElementById('quickAddMemberBtn').addEventListener('click', () => {
      this.quickAddMember();
    });
    document.getElementById('quickAddMemberInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        this.quickAddMember();
      }
    });
    document.getElementById('copyInviteCodeBtn').addEventListener('click', () => {
      const code = (this.activeGroup && this.activeGroup.invite_code) || '';
      if (code) {
        navigator.clipboard.writeText(code);
        this.showToast(`Invite code "${code}" copied! Share it with friends.`);
      }
    });

    // Filters
    document.getElementById('expenseSearchInput').addEventListener('input', () => {
      this.renderExpensesList();
    });
    document.getElementById('expenseCategoryFilter').addEventListener('change', () => {
      this.renderExpensesList();
    });
    const startEl = document.getElementById('expenseStartDate');
    const endEl = document.getElementById('expenseEndDate');
    if (startEl) startEl.addEventListener('change', () => this.renderExpensesList());
    if (endEl) endEl.addEventListener('change', () => this.renderExpensesList());

    // Visualizer & Studio Algorithm Controls (kept in sync)
    const syncAlgo = (val) => {
      this.selectedAlgo = val;
      const vSel = document.getElementById('visualizerAlgoSelect');
      const sSel = document.getElementById('studioAlgoSelect');
      if (vSel) vSel.value = val;
      if (sSel) sSel.value = val;
      this.loadOptimization();
    };
    document.getElementById('visualizerAlgoSelect').addEventListener('change', (e) => syncAlgo(e.target.value));
    const studioSel = document.getElementById('studioAlgoSelect');
    if (studioSel) studioSel.addEventListener('change', (e) => syncAlgo(e.target.value));
    document.getElementById('btnGraphOriginal').addEventListener('click', () => {
      this.setGraphMode('original');
    });
    document.getElementById('btnGraphOptimized').addEventListener('click', () => {
      this.setGraphMode('optimized');
    });

    // Step Player
    document.getElementById('stepPlayPauseBtn').addEventListener('click', () => this.toggleStepPlay());
    document.getElementById('stepPrevBtn').addEventListener('click', () => this.stepBackward());
    document.getElementById('stepNextBtn').addEventListener('click', () => this.stepForward());
    document.getElementById('stepResetBtn').addEventListener('click', () => this.goToStep(0));
    document.getElementById('stepSpeedSelect').addEventListener('change', (e) => {
      const sp = parseFloat(e.target.value) || 1;
      this.playSpeedMs = Math.round(1200 / sp);
      if (this.isPlaying) {
        this.pauseStepPlay();
        this.startStepPlay();
      }
    });

    // Benchmark Refresh
    document.getElementById('reRunBenchmarkBtn').addEventListener('click', () => {
      this.loadBenchmark();
    });

    // Export buttons
    document.getElementById('exportCsvBtn').addEventListener('click', () => {
      if (!this.activeGroupId) return;
      if (this.useOfflineFallback) {
        const rows = [['ID', 'Date', 'Title', 'Category', 'Amount', 'Split Type']];
        this.expenses.forEach(e => rows.push([e.id, e.date, `"${e.title}"`, e.category, e.amount.toFixed(2), e.split_type]));
        const blob = new Blob([rows.map(r => r.join(',')).join('\n')], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `group_${this.activeGroupId}_expenses.csv`;
        a.click();
        URL.revokeObjectURL(url);
        return;
      }
      window.location.href = `${API_BASE}/api/groups/${this.activeGroupId}/export-csv`;
    });
    document.getElementById('exportReportBtn').addEventListener('click', async () => {
      if (!this.activeGroupId) return;
      try {
        const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/export-report`);
        if (data.success && data.markdown) {
          navigator.clipboard.writeText(data.markdown);
          this.showToast('Settlement report copied to clipboard!');
        }
      } catch (err) {
        this.showToast('Failed to export report', 'danger');
      }
    });

    // Theme toggle
    document.getElementById('themeToggleBtn').addEventListener('click', () => {
      document.body.classList.toggle('light-theme');
      const isLight = document.body.classList.contains('light-theme');
      document.getElementById('themeToggleBtn').textContent = isLight ? 'Dark' : 'Light';
    });

    // AI Financial Copilot
    const copilotBtn = document.getElementById('openCopilotBtn');
    const copilotClose = document.getElementById('copilotCloseBtn');
    if (copilotBtn) {
      copilotBtn.addEventListener('click', () => this.toggleCopilot());
    }
    if (copilotClose) {
      copilotClose.addEventListener('click', () => this.toggleCopilot(false));
    }
    document.querySelectorAll('.copilot-prompt-chip').forEach(chip => {
      chip.addEventListener('click', () => {
        const promptText = chip.dataset.prompt || chip.textContent;
        this.sendCopilotMessage(promptText);
      });
    });
  }

  switchTab(tabId) {
    let activeTitle = 'Cash Flow Minimizer';
    document.querySelectorAll('.nav-tab-btn').forEach(btn => {
      const isTarget = btn.dataset.tab === tabId;
      btn.classList.toggle('active', isTarget);
      if (isTarget && btn.dataset.title) activeTitle = btn.dataset.title;
    });
    document.querySelectorAll('.tab-content-panel').forEach(panel => {
      panel.classList.toggle('active', panel.id === tabId);
    });

    const titleEl = document.getElementById('activeViewTitle');
    if (titleEl) titleEl.textContent = activeTitle;
    this.toggleMobileSidebar(false);

    if (tabId === 'tab-visualizer') {
      setTimeout(() => this.graphVis.resize(), 60);
    }
  }

  closeModals() {
    document.querySelectorAll('.modal-overlay').forEach(m => m.classList.remove('active'));
  }

  // --------------------------------------------------------------------------
  // Data Loading
  // --------------------------------------------------------------------------
  async loadInitialData() {
    try {
      // 1. Get Current User & All Users
      const meData = await this.apiFetch('/api/auth/me');
      if (meData.authenticated) {
        this.currentUser = meData.user;
      }

      const usersData = await this.apiFetch('/api/users');
      if (usersData.success) {
        this.allUsers = usersData.users;
        this.renderUserSelector();
      }

      // 2. Get Groups
      const groupsData = await this.apiFetch('/api/groups');
      if (groupsData.success && groupsData.groups.length > 0) {
        this.groups = groupsData.groups;
        this.renderGroupSelector();
        // Select first group
        await this.selectGroup(this.groups[0].id);
      } else {
        this.groups = [];
        this.activeGroup = null;
        this.activeGroupMembers = [];
        this.renderGroupSelector();
        this.renderUserSelector();
        this.renderGroupMembers();
        this.showToast('Welcome! Click "+ New Group" to create a group for your people.', 'warning');
      }
    } catch (err) {
      console.error('Initial data load failed:', err);
    }
  }

  renderUserSelector() {
    const sel = document.getElementById('userSelector');
    if (this.activeGroupMembers && this.activeGroupMembers.length > 0) {
      sel.innerHTML = this.activeGroupMembers.map(m => `
        <option value="${m.user_id}" ${this.currentUser && this.currentUser.id === m.user_id ? 'selected' : ''}>
          ${m.user_name}
        </option>
      `).join('');
    } else if (this.currentUser) {
      sel.innerHTML = `<option value="${this.currentUser.id}" selected>${this.currentUser.name}</option>`;
    } else {
      sel.innerHTML = '<option value="">No member</option>';
    }
  }

  renderGroupSelector() {
    const sel = document.getElementById('groupSelector');
    if (!this.groups || this.groups.length === 0) {
      sel.innerHTML = '<option value="">No groups yet</option>';
      return;
    }
    sel.innerHTML = this.groups.map(g => `
      <option value="${g.id}" ${this.activeGroupId === g.id ? 'selected' : ''}>
        ${g.name} (${g.category})
      </option>
    `).join('');
  }

  async switchUserPersona(userId) {
    try {
      const data = await this.apiFetch('/api/auth/switch-demo-user', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId })
      });
      if (data.success) {
        this.currentUser = data.user;
        this.showToast(`Switched active user to ${this.currentUser.name}`);
        const groupsData = await this.apiFetch('/api/groups');
        if (groupsData.success && groupsData.groups.length > 0) {
          this.groups = groupsData.groups;
          this.renderGroupSelector();
          if (!this.groups.some(g => g.id === this.activeGroupId)) {
            await this.selectGroup(this.groups[0].id);
            return;
          }
        }
        this.updateUserKpi();
      }
    } catch (err) {
      console.error(err);
    }
  }

  async selectGroup(groupId) {
    this.activeGroupId = groupId;
    this.pauseStepPlay();

    try {
      // 1. Group details & members
      const gData = await this.apiFetch(`/api/groups/${groupId}`);
      if (gData.success) {
        this.activeGroup = gData.group;
        this.activeGroupMembers = gData.members;
        document.getElementById('groupMemberCountBadge').textContent = `${this.activeGroupMembers.length} members`;
        document.getElementById('groupInviteCodeText').textContent = (this.activeGroup && this.activeGroup.invite_code) || '---';

        const topNameEl = document.getElementById('topbarGroupName');
        if (topNameEl && this.activeGroup) {
          topNameEl.textContent = `${this.activeGroup.name} (${this.activeGroup.category})`;
        }
        const currBadge = document.getElementById('kpiCurrencyBadge');
        if (currBadge && this.activeGroup) {
          currBadge.textContent = this.activeGroup.currency_code || 'USD';
        }

        const sym = this.getCurrencySymbol();
        if (this.graphVis) this.graphVis.currencySymbol = sym;
        if (this.heapVis) this.heapVis.setCurrencySymbol(sym);

        this.renderUserSelector();
        this.renderGroupMembers();
        this.inspectGraphNode(null);
      }

      // 2. Load group expenses, balances, optimization, activity, settlements
      await Promise.all([
        this.loadExpenses(),
        this.loadBalances(),
        this.loadSettlements(),
        this.loadActivity(),
        this.loadAnalytics(),
        this.loadOptimization(),
        this.loadBenchmark()
      ]);
      this.updateCopilotStatusBanner();
    } catch (err) {
      console.error('Error loading group data:', err);
    }
  }

  async loadExpenses() {
    const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/expenses`);
    if (data.success) {
      this.expenses = data.expenses;
      this.renderExpensesList();
      document.getElementById('kpiExpenseCount').textContent = `${this.expenses.length} recorded expenses`;
      const navBadge = document.getElementById('navExpenseCount');
      if (navBadge) navBadge.textContent = this.expenses.length;
    }
  }

  async loadBalances() {
    const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/balances`);
    if (data.success) {
      this.balanceData = data.data;
      document.getElementById('kpiTotalExpenses').textContent = this.fmt(this.balanceData.total_expenses);
      document.getElementById('kpiOriginalDebtsCount').textContent =
        (this.balanceData.original_graph_data.links || []).length;

      const consBadge = document.getElementById('conservationStatusBadge');
      if (consBadge) {
        consBadge.textContent = this.balanceData.is_balanced ? `Verified Sum = ${this.fmt(0)}` : 'Imbalance Detected';
      }

      this.renderOverviewBalances();
      this.renderContributionChart();
      this.updateUserKpi();
    }
  }

  async loadSettlements() {
    const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/settlements`);
    if (data.success) {
      this.settlements = data.settlements;
      this.renderCompletedSettlements();
    }
  }

  async loadActivity() {
    const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/activity`);
    if (data.success) {
      const container = document.getElementById('activityLogsList');
      if (data.activity.length === 0) {
        container.innerHTML = '<span style="color: var(--text-muted); font-size: 12px;">No activity yet.</span>';
        return;
      }
      container.innerHTML = data.activity.map(l => `
        <div style="background: var(--bg-elevated); padding: 10px 12px; border-radius: 6px; font-size: 12px; border-left: 3px solid var(--accent);">
          <div style="font-weight: 600; color: var(--text-primary); margin-bottom: 2px;">${l.details}</div>
          <div style="color: var(--text-muted); font-size: 11px;">By ${l.user_name} &bull; ${l.created_at}</div>
        </div>
      `).join('');
    }
  }

  async loadAnalytics() {
    const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/analytics`);
    if (data.success) {
      const catContainer = document.getElementById('categoryBreakdownContainer');
      if (data.category_data.length === 0) {
        catContainer.innerHTML = '<div class="empty-state-box" style="padding: 20px; font-size: 12px;">No category spending yet.</div>';
        return;
      }
      const colors = ['#6366f1', '#06b6d4', '#10b981', '#f59e0b', '#f43f5e', '#8b5cf6'];
      catContainer.innerHTML = data.category_data.map((c, idx) => `
        <div class="bar-chart-row">
          <div style="display: flex; justify-content: space-between; font-size: 12px;">
            <span style="font-weight: 600;">${c.category}</span>
            <span class="mono">${this.fmt(c.amount)} (${c.percentage}%)</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width: ${c.percentage}%; background: ${colors[idx % colors.length]};"></div>
          </div>
        </div>
      `).join('');
    }
  }

  async loadOptimization() {
    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/optimize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ algorithm: this.selectedAlgo })
      });
      if (data.success) {
        this.optimizationResult = data;
        const optCount = data.result.optimized_transactions_count;
        const savedCount = data.result.transactions_saved;
        const pct = data.result.reduction_percentage;

        document.getElementById('kpiOptimizedCount').textContent = optCount;
        document.getElementById('kpiSavedBadge').textContent = `-${pct}% (${savedCount} saved)`;
        document.getElementById('settlementPlanCountBadge').textContent = `${optCount} payments`;
        const navSett = document.getElementById('navSettlementCount');
        if (navSett) navSett.textContent = optCount;

        this.setGraphMode(this.graphMode);
        this.renderProposedSettlements();

        // Reset step-by-step player
        this.currentStepIndex = 0;
        this.renderCurrentStep();
      }
    } catch (err) {
      console.error('Optimization fetch failed:', err);
    }
  }

  async loadBenchmark() {
    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/benchmark`);
      if (data.success) {
        this.benchmarkData = data.benchmark;
        this.renderBenchmarkStudio();
      }
    } catch (err) {
      console.error('Benchmark load failed:', err);
    }
  }

  // --------------------------------------------------------------------------
  // UI Renderers
  // --------------------------------------------------------------------------
  updateUserKpi() {
    if (!this.currentUser || !this.balanceData) return;
    const valEl = document.getElementById('kpiUserBalance');
    const badgeEl = document.getElementById('kpiUserStatusBadge');
    const subEl = document.getElementById('kpiUserStatusSubtext');

    const mb = this.balanceData.member_balances.find(m => m.user_id === this.currentUser.id);
    if (!mb) {
      valEl.textContent = this.fmt(0);
      valEl.style.color = 'var(--text-primary)';
      badgeEl.className = 'kpi-badge badge-neutral';
      badgeEl.textContent = 'Viewer';
      subEl.textContent = 'Not a member of this group';
      return;
    }

    const bal = mb.net_balance;
    if (bal > 0) {
      valEl.textContent = `+${this.fmt(bal)}`;
      valEl.style.color = '#34d399';
      badgeEl.className = 'kpi-badge badge-success';
      badgeEl.textContent = 'Creditor (Owed)';
      subEl.textContent = 'You are owed money by the group';
    } else if (bal < 0) {
      valEl.textContent = `-${this.fmt(Math.abs(bal))}`;
      valEl.style.color = '#fb7185';
      badgeEl.className = 'kpi-badge badge-danger';
      badgeEl.textContent = 'Debtor (Owes)';
      subEl.textContent = 'You owe money to the group';
    } else {
      valEl.textContent = this.fmt(0);
      valEl.style.color = 'var(--text-primary)';
      badgeEl.className = 'kpi-badge badge-neutral';
      badgeEl.textContent = 'Settled';
      subEl.textContent = 'You are completely settled up';
    }
    this.updateCopilotStatusBanner();
  }

  renderGroupMembers() {
    const container = document.getElementById('groupMembersList');
    if (!container) return;
    if (!this.activeGroupMembers.length) {
      container.innerHTML = '<span style="color: var(--text-muted); font-size: 12px;">No members in this group yet.</span>';
      return;
    }
    container.innerHTML = this.activeGroupMembers.map(m => `
      <div style="background: var(--bg-elevated); border: 1px solid var(--border-subtle); border-radius: 8px; padding: 8px 10px; display: flex; justify-content: space-between; align-items: center; font-size: 12px;">
        <div class="member-avatar-chip">
          <span class="avatar-circle">${this.initials(m.user_name)}</span>
          <div>
            <div style="font-weight: 600; color: var(--text-primary);">${m.user_name}</div>
            <div style="font-size: 10px; color: var(--text-muted); text-transform: uppercase;">${m.role}</div>
          </div>
        </div>
        <button class="btn btn-outline-danger btn-sm" style="padding: 2px 7px;" onclick="window.app.removeGroupMember(${m.user_id})" title="Remove member">&times;</button>
      </div>
    `).join('');
  }

  async quickAddMember() {
    const input = document.getElementById('quickAddMemberInput');
    const raw = (input.value || '').trim();
    if (!raw || !this.activeGroupId) return;

    const payload = raw.includes('@') ? { email: raw } : { name: raw };
    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/members`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (!data.success) {
        this.showToast(data.error || 'Could not add member', 'danger');
        return;
      }
      input.value = '';
      this.showToast(`Added ${data.member.user_name} to the group!`);
      const usersData = await this.apiFetch('/api/users');
      if (usersData.success) {
        this.allUsers = usersData.users;
        this.renderUserSelector();
      }
      await this.selectGroup(this.activeGroupId);
    } catch (err) {
      this.showToast('Failed to add member', 'danger');
    }
  }

  async removeGroupMember(userId) {
    if (!confirm('Remove this member from the group? (Allowed only if their balance is settled.)')) return;
    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/members/${userId}`, {
        method: 'DELETE'
      });
      if (!data.success) {
        this.showToast(data.error || 'Cannot remove member', 'danger');
        return;
      }
      this.showToast('Member removed from group.');
      await this.selectGroup(this.activeGroupId);
    } catch (err) {
      this.showToast('Failed to remove member', 'danger');
    }
  }

  renderOverviewBalances() {
    const tbody = document.getElementById('overviewBalancesTableBody');
    if (!this.balanceData || !this.balanceData.member_balances) return;

    tbody.innerHTML = this.balanceData.member_balances.map(m => {
      const isCreditor = m.status === 'creditor';
      const isDebtor = m.status === 'debtor';
      const badgeClass = isCreditor ? 'status-creditor' : (isDebtor ? 'status-debtor' : 'status-settled');
      const badgeText = isCreditor ? 'Creditor' : (isDebtor ? 'Debtor' : 'Settled');
      const sign = m.net_balance > 0 ? '+' : (m.net_balance < 0 ? '-' : '');
      const color = isCreditor ? 'var(--creditor)' : (isDebtor ? 'var(--debtor)' : 'var(--text-muted)');

      return `
        <tr>
          <td>
            <div class="member-avatar-chip">
              <span class="avatar-circle">${this.initials(m.name)}</span>
              <span style="font-weight: 600;">${m.name}</span>
            </div>
          </td>
          <td class="mono" style="color: var(--text-secondary);">${this.fmt(m.total_paid)}</td>
          <td class="mono" style="color: var(--text-secondary);">${this.fmt(m.total_owed)}</td>
          <td class="mono" style="font-weight: 700; color: ${color};">
            ${sign}${this.fmt(Math.abs(m.net_balance))}
          </td>
          <td>
            <span class="balance-status-badge ${badgeClass}">${badgeText}</span>
          </td>
        </tr>
      `;
    }).join('');
  }

  renderContributionChart() {
    const container = document.getElementById('memberContributionChart');
    if (!container || !this.balanceData || !this.balanceData.member_balances) return;
    const members = this.balanceData.member_balances;
    const maxVal = Math.max(1, ...members.flatMap(m => [m.total_paid, m.total_owed]));

    if (members.every(m => m.total_paid === 0 && m.total_owed === 0)) {
      container.innerHTML = '<div class="empty-state-box" style="padding: 20px; font-size: 12px;">Add an expense to compare member contributions.</div>';
      return;
    }

    container.innerHTML = members.map(m => {
      const paidPct = Math.round((m.total_paid / maxVal) * 100);
      const owedPct = Math.round((m.total_owed / maxVal) * 100);
      return `
        <div class="bar-chart-row">
          <div style="display: flex; justify-content: space-between; font-size: 12px;">
            <span style="font-weight: 600;">${m.name}</span>
            <span class="mono" style="font-size: 11px; color: var(--text-secondary);">
              Paid ${this.fmt(m.total_paid)} &bull; Share ${this.fmt(m.total_owed)}
            </span>
          </div>
          <div class="bar-track" title="Paid">
            <div class="bar-fill" style="width: ${paidPct}%; background: var(--creditor);"></div>
          </div>
          <div class="bar-track" title="Share">
            <div class="bar-fill" style="width: ${owedPct}%; background: var(--accent);"></div>
          </div>
        </div>
      `;
    }).join('');
  }

  renderExpensesList() {
    const searchVal = document.getElementById('expenseSearchInput').value.toLowerCase().trim();
    const catVal = document.getElementById('expenseCategoryFilter').value;
    const startVal = (document.getElementById('expenseStartDate') || {}).value || '';
    const endVal = (document.getElementById('expenseEndDate') || {}).value || '';

    let filtered = this.expenses.filter(e => {
      const matchesSearch = !searchVal || e.title.toLowerCase().includes(searchVal);
      const matchesCat = !catVal || e.category === catVal;
      const matchesStart = !startVal || e.date >= startVal;
      const matchesEnd = !endVal || e.date <= endVal;
      return matchesSearch && matchesCat && matchesStart && matchesEnd;
    });

    document.getElementById('expensesCountText').textContent = `${filtered.length} of ${this.expenses.length} expenses`;

    const container = document.getElementById('expensesListGrid');
    if (filtered.length === 0) {
      container.innerHTML = `
        <div class="empty-state-box">
          <div style="font-weight: 600; color: var(--text-primary); margin-bottom: 4px;">No expenses recorded</div>
          <div style="font-size: 12px;">Click "+ Add Expense" to record your first shared bill.</div>
        </div>
      `;
      return;
    }

    container.innerHTML = filtered.map(e => {
      const payersHtml = e.payers.map(p => `
        <span class="payer-pill">${p.user_name}: ${this.fmt(p.amount_paid)}</span>
      `).join('');

      return `
        <div class="expense-row-card">
          <div class="expense-main-info">
            <div class="category-icon-box">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            </div>
            <div>
              <div class="expense-title">${e.title}</div>
              <div class="expense-meta">
                <span>${e.date}</span> &bull;
                <span>${e.category}</span> &bull;
                <span class="split-type-pill">${e.split_type} split</span>
                ${e.is_recurring ? '<span class="payer-pill" style="border-color: var(--accent-border); color: var(--accent); background: var(--accent-soft);">Recurring</span>' : ''}
              </div>
              <div class="expense-payers-pills">
                <span style="font-size: 11px; color: var(--text-muted); align-self: center;">Paid by:</span>
                ${payersHtml}
              </div>
            </div>
          </div>
          <div class="expense-amount-box">
            <div class="expense-amount">${this.fmt(e.amount)}</div>
            <div style="display: flex; gap: 6px;">
              <button class="btn btn-secondary btn-sm" onclick="window.app.openEditExpenseModal(${e.id})">Edit</button>
              <button class="btn btn-outline-danger btn-sm" onclick="window.app.deleteExpense(${e.id})">Delete</button>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  renderBenchmarkStudio() {
    if (!this.benchmarkData) return;
    document.getElementById('benchmarkInsightBox').innerHTML = `
      <strong>Benchmark Summary:</strong> ${this.benchmarkData.insight}
    `;

    const grid = document.getElementById('benchmarkCardsGrid');
    grid.innerHTML = this.benchmarkData.comparison.map(algo => {
      const isOptimal = algo.is_guaranteed_optimal;
      return `
        <div class="benchmark-card ${isOptimal ? 'highlight-optimal' : ''}">
          <div class="benchmark-header">
            <div>
              <div class="benchmark-title">${algo.name}</div>
              <div style="font-size: 11px; color: var(--text-muted);">${algo.data_structures}</div>
            </div>
            <span class="kpi-badge ${isOptimal ? 'badge-success' : 'badge-neutral'}">
              ${isOptimal ? 'Optimal' : 'Heuristic'}
            </span>
          </div>

          <p style="font-size: 12px; color: var(--text-secondary); line-height: 1.5;">
            ${algo.description}
          </p>

          <div style="margin-top: 4px;">
            <div class="benchmark-metric-row">
              <span class="metric-label">Transactions Generated</span>
              <span class="metric-val" style="color: ${isOptimal ? 'var(--creditor)' : 'var(--text-primary)'}; font-size: 16px;">
                ${algo.transactions_count}
              </span>
            </div>
            <div class="benchmark-metric-row">
              <span class="metric-label">Execution Time</span>
              <span class="metric-val">${algo.execution_time_us} &micro;s (${algo.execution_time_ms} ms)</span>
            </div>
            <div class="benchmark-metric-row">
              <span class="metric-label">Time Complexity</span>
              <span class="metric-val">${algo.time_complexity}</span>
            </div>
            <div class="benchmark-metric-row">
              <span class="metric-label">Space Complexity</span>
              <span class="metric-val">${algo.space_complexity}</span>
            </div>
            <div class="benchmark-metric-row">
              <span class="metric-label">Optimality Guarantee</span>
              <span class="metric-val" style="font-size: 11px;">${algo.optimality_label}</span>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  renderProposedSettlements() {
    const container = document.getElementById('proposedSettlementsList');
    if (!this.optimizationResult || !this.optimizationResult.result.settlement_plan) return;

    const plan = this.optimizationResult.result.settlement_plan;
    if (plan.length === 0) {
      container.innerHTML = `
        <div class="empty-state-box" style="color: var(--creditor); border-color: var(--creditor-border); background: var(--creditor-soft);">
          All group members are completely settled. No payments required.
        </div>
      `;
      return;
    }

    container.innerHTML = plan.map((s, idx) => `
      <div class="settlement-card">
        <div class="settlement-actors">
          <span class="mono" style="font-size: 11px; color: var(--text-muted);">#${idx + 1}</span>
          <span class="actor-debtor">${s.sender}</span>
          <span class="actor-arrow">&rarr;</span>
          <span class="actor-creditor">${s.receiver}</span>
        </div>
        <div style="display: flex; align-items: center; gap: 12px;">
          <div class="settlement-amount">${this.fmt(s.amount)}</div>
          <button class="btn btn-success btn-sm" onclick="window.app.recordSettlementPayment('${s.sender}', '${s.receiver}', ${s.amount})">
            Mark Paid
          </button>
        </div>
      </div>
    `).join('');
  }

  renderCompletedSettlements() {
    const container = document.getElementById('completedSettlementsList');
    document.getElementById('completedCountBadge').textContent = `${this.settlements.length} completed`;

    if (this.settlements.length === 0) {
      container.innerHTML = '<div class="empty-state-box" style="padding: 24px; font-size: 12px;">No confirmed settlements recorded yet.</div>';
      return;
    }

    container.innerHTML = this.settlements.map(st => `
      <div style="background: var(--bg-elevated); border: 1px solid var(--border-subtle); border-radius: 8px; padding: 10px 14px; display: flex; justify-content: space-between; align-items: center;">
        <div>
          <div style="font-size: 13px; font-weight: 600;">
            <span style="color: var(--debtor);">${st.payer_name}</span> paid <span style="color: var(--creditor);">${st.receiver_name}</span>
          </div>
          <div style="font-size: 11px; color: var(--text-muted);">${st.settled_at || st.created_at} &bull; ${st.notes}</div>
        </div>
        <div class="mono" style="font-size: 14px; font-weight: 700; color: var(--creditor);">
          ${this.fmt(st.amount)}
        </div>
      </div>
    `).join('');
  }

  inspectGraphNode(nodeId) {
    const box = document.getElementById('graphInspectorBody');
    if (!box) return;
    if (!nodeId || !this.balanceData) {
      box.innerHTML = 'Click any participant node or debt arrow on the graph to inspect incoming &amp; outgoing balances, or drag nodes to rearrange.';
      return;
    }
    const mb = (this.balanceData.member_balances || []).find(m => m.name === nodeId);
    const links = (this.graphVis && this.graphVis.links) || [];
    const outgoing = links.filter(l => l.source === nodeId);
    const incoming = links.filter(l => l.target === nodeId);

    const bal = mb ? mb.net_balance : 0;
    const balColor = bal > 0 ? 'var(--creditor)' : (bal < 0 ? 'var(--debtor)' : 'var(--text-muted)');
    const sign = bal > 0 ? '+' : (bal < 0 ? '-' : '');

    box.innerHTML = `
      <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
        <span class="avatar-circle" style="width: 34px; height: 34px; font-size: 13px;">${this.initials(nodeId)}</span>
        <div>
          <div style="font-size: 14px; font-weight: 700; color: var(--text-primary);">${nodeId}</div>
          <div class="mono" style="font-size: 12px; font-weight: 700; color: ${balColor};">Net: ${sign}${this.fmt(Math.abs(bal))}</div>
        </div>
      </div>
      ${mb ? `
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px;">
          <div style="background: var(--bg-card); border: 1px solid var(--border-subtle); padding: 8px; border-radius: 6px;">
            <div style="font-size: 10px; color: var(--text-muted);">TOTAL PAID</div>
            <div class="mono" style="font-weight: 700; color: var(--text-primary);">${this.fmt(mb.total_paid)}</div>
          </div>
          <div style="background: var(--bg-card); border: 1px solid var(--border-subtle); padding: 8px; border-radius: 6px;">
            <div style="font-size: 10px; color: var(--text-muted);">TOTAL SHARE</div>
            <div class="mono" style="font-weight: 700; color: var(--text-primary);">${this.fmt(mb.total_owed)}</div>
          </div>
        </div>
      ` : ''}
      <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px;">PAYS TO (${outgoing.length})</div>
      <div style="margin-bottom: 10px;">
        ${outgoing.length ? outgoing.map(l => `<div style="display:flex; justify-content:space-between; padding: 3px 0;"><span>&rarr; ${l.target}</span><span class="mono" style="color: var(--debtor);">${this.fmt(l.amount)}</span></div>`).join('') : '<div style="color: var(--text-muted);">None</div>'}
      </div>
      <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); margin-bottom: 4px;">RECEIVES FROM (${incoming.length})</div>
      <div>
        ${incoming.length ? incoming.map(l => `<div style="display:flex; justify-content:space-between; padding: 3px 0;"><span>&larr; ${l.source}</span><span class="mono" style="color: var(--creditor);">${this.fmt(l.amount)}</span></div>`).join('') : '<div style="color: var(--text-muted);">None</div>'}
      </div>
    `;
  }

  inspectGraphEdge(edge) {
    const box = document.getElementById('graphInspectorBody');
    if (!box || !edge) return;
    box.innerHTML = `
      <div style="font-size: 11px; font-weight: 700; color: var(--accent); text-transform: uppercase; margin-bottom: 6px;">Selected Debt Edge</div>
      <div style="background: var(--bg-card); border: 1px solid var(--border-subtle); padding: 12px; border-radius: 8px;">
        <div style="font-size: 13px; margin-bottom: 6px;">
          <strong style="color: var(--debtor);">${edge.source}</strong> owes <strong style="color: var(--creditor);">${edge.target}</strong>
        </div>
        <div class="mono" style="font-size: 18px; font-weight: 700; color: var(--text-primary);">${this.fmt(edge.amount)}</div>
      </div>
    `;
  }

  setGraphMode(mode) {
    this.graphMode = mode;
    document.getElementById('btnGraphOriginal').classList.toggle('active', mode === 'original');
    document.getElementById('btnGraphOptimized').classList.toggle('active', mode === 'optimized');

    if (!this.optimizationResult || !this.optimizationResult.graphs) return;

    if (mode === 'original') {
      this.graphVis.setData(this.optimizationResult.graphs.original, 'original');
    } else {
      this.graphVis.setData(this.optimizationResult.graphs.optimized, 'optimized');
    }
  }

  // --------------------------------------------------------------------------
  // Step-by-Step Educational Algorithm Playback
  // --------------------------------------------------------------------------
  renderCurrentStep() {
    if (!this.optimizationResult || !this.optimizationResult.result.steps) return;
    const steps = this.optimizationResult.result.steps;
    if (steps.length === 0) return;

    const step = steps[this.currentStepIndex];
    if (!step) return;

    document.getElementById('stepCounterDisplay').textContent = `Step ${this.currentStepIndex + 1} of ${steps.length}`;
    const pct = ((this.currentStepIndex + 1) / steps.length) * 100;
    document.getElementById('stepProgressBar').style.width = `${pct}%`;

    document.getElementById('stepNarrationBox').textContent = step.description;

    // Update Heaps
    this.heapVis.update(
      step.creditors_heap || [],
      step.debtors_heap || [],
      step.creditor,
      step.debtor
    );

    // Highlight active edge on canvas
    if (step.debtor && step.creditor) {
      this.graphVis.setHighlight(step.debtor, step.creditor, step.settled_amount);
    } else {
      this.graphVis.clearHighlight();
    }

    // Update live balances & settled list inside Algorithm Studio
    const liveBalEl = document.getElementById('studioLiveBalances');
    if (liveBalEl && step.active_balances) {
      liveBalEl.innerHTML = Object.entries(step.active_balances).map(([name, val]) => {
        const color = val > 0 ? 'var(--creditor)' : (val < 0 ? 'var(--debtor)' : 'var(--text-muted)');
        const sign = val > 0 ? '+' : (val < 0 ? '-' : '');
        return `
          <div style="background: var(--bg-card); border: 1px solid var(--border-subtle); border-radius: 6px; padding: 5px 10px; font-size: 12px;">
            <span style="font-weight: 600;">${name}:</span>
            <span class="mono" style="color: ${color}; font-weight: 700;">${sign}${this.fmt(Math.abs(val))}</span>
          </div>
        `;
      }).join('');
    }

    const settledEl = document.getElementById('studioSettledSoFar');
    if (settledEl) {
      const list = step.current_settlements || [];
      settledEl.innerHTML = list.length
        ? list.map((s, idx) => `<div><span class="mono" style="color: var(--text-muted);">#${idx + 1}</span> <strong style="color: var(--debtor);">${s.sender}</strong> &rarr; <strong style="color: var(--creditor);">${s.receiver}</strong> <span class="mono" style="float:right;">${this.fmt(s.amount)}</span></div>`).join('')
        : '<span style="color: var(--text-muted);">No transactions executed yet at this step.</span>';
    }
  }

  toggleStepPlay() {
    if (this.isPlaying) {
      this.pauseStepPlay();
    } else {
      this.startStepPlay();
    }
  }

  startStepPlay() {
    if (!this.optimizationResult || !this.optimizationResult.result.steps) return;
    const steps = this.optimizationResult.result.steps;
    if (steps.length === 0) return;

    if (this.currentStepIndex >= steps.length - 1) {
      this.currentStepIndex = 0;
    }

    this.isPlaying = true;
    const btn = document.getElementById('stepPlayPauseBtn');
    btn.innerHTML = '&#10074;&#10074; Pause';
    btn.className = 'btn btn-primary btn-sm';

    this.playTimer = setInterval(() => {
      if (this.currentStepIndex < steps.length - 1) {
        this.currentStepIndex++;
        this.renderCurrentStep();
      } else {
        this.pauseStepPlay();
      }
    }, this.playSpeedMs);
  }

  pauseStepPlay() {
    this.isPlaying = false;
    clearInterval(this.playTimer);
    this.playTimer = null;
    const btn = document.getElementById('stepPlayPauseBtn');
    if (btn) {
      btn.innerHTML = '&#9658; Auto Play';
      btn.className = 'btn btn-secondary btn-sm';
    }
  }

  stepForward() {
    this.pauseStepPlay();
    if (!this.optimizationResult || !this.optimizationResult.result.steps) return;
    if (this.currentStepIndex < this.optimizationResult.result.steps.length - 1) {
      this.currentStepIndex++;
      this.renderCurrentStep();
    }
  }

  stepBackward() {
    this.pauseStepPlay();
    if (this.currentStepIndex > 0) {
      this.currentStepIndex--;
      this.renderCurrentStep();
    }
  }

  goToStep(idx) {
    this.pauseStepPlay();
    this.currentStepIndex = idx;
    this.renderCurrentStep();
  }

  // --------------------------------------------------------------------------
  // Expense Modal (Add & Edit)
  // --------------------------------------------------------------------------
  openAddExpenseModal(expenseToEdit = null) {
    document.getElementById('expEditId').value = expenseToEdit ? expenseToEdit.id : '';
    document.getElementById('expenseModalTitle').textContent = expenseToEdit ? 'Edit Group Expense' : '+ Add Group Expense';
    document.getElementById('expSubmitBtn').textContent = expenseToEdit ? 'Update Expense' : 'Save Expense';
    document.getElementById('expCurrencySymbol').textContent = this.getCurrencySymbol();

    document.getElementById('expTitle').value = expenseToEdit ? expenseToEdit.title : '';
    document.getElementById('expAmount').value = expenseToEdit ? expenseToEdit.amount : '';
    document.getElementById('expCategory').value = expenseToEdit ? expenseToEdit.category : 'Other';
    document.getElementById('expDate').value = expenseToEdit ? expenseToEdit.date : new Date().toISOString().slice(0, 10);
    document.getElementById('expNotes').value = expenseToEdit ? (expenseToEdit.notes || '') : '';
    document.getElementById('expSplitType').value = expenseToEdit ? expenseToEdit.split_type : 'equal';

    const isRecurring = expenseToEdit ? !!expenseToEdit.is_recurring : false;
    document.getElementById('expRecurring').checked = isRecurring;
    document.getElementById('expRecurrenceInterval').style.display = isRecurring ? 'inline-block' : 'none';
    if (expenseToEdit && expenseToEdit.recurrence_interval && expenseToEdit.recurrence_interval !== 'none') {
      document.getElementById('expRecurrenceInterval').value = expenseToEdit.recurrence_interval;
    }

    // Populate Single Payer Select
    const singlePayerSel = document.getElementById('expSinglePayer');
    const firstPayerId = expenseToEdit && expenseToEdit.payers.length ? expenseToEdit.payers[0].user_id : (this.currentUser ? this.currentUser.id : null);
    singlePayerSel.innerHTML = this.activeGroupMembers.map(m => `
      <option value="${m.user_id}" ${firstPayerId === m.user_id ? 'selected' : ''}>
        ${m.user_name}
      </option>
    `).join('');

    // Populate Multi Payer inputs
    const isMulti = expenseToEdit ? expenseToEdit.payers.length > 1 : false;
    document.getElementById('chkMultiPayer').checked = isMulti;
    this.toggleMultiPayer();

    const payerMap = {};
    if (expenseToEdit) {
      expenseToEdit.payers.forEach(p => { payerMap[p.user_id] = p.amount_paid; });
    }

    const multiContainer = document.getElementById('multiPayerContainer');
    multiContainer.innerHTML = this.activeGroupMembers.map(m => `
      <div style="display: flex; justify-content: space-between; align-items: center; font-size: 12px;">
        <span>${m.user_name}</span>
        <input type="number" step="0.01" min="0" placeholder="0.00" value="${payerMap[m.user_id] || ''}" class="form-input multi-payer-amount" data-user-id="${m.user_id}" style="max-width: 120px; padding: 4px 8px;">
      </div>
    `).join('');

    this.renderSplitInputs(expenseToEdit);
    document.getElementById('modalAddExpense').classList.add('active');
  }

  openEditExpenseModal(expenseId) {
    const exp = this.expenses.find(e => e.id === expenseId);
    if (!exp) return;
    this.openAddExpenseModal(exp);
  }

  toggleMultiPayer() {
    const isMulti = document.getElementById('chkMultiPayer').checked;
    document.getElementById('singlePayerContainer').style.display = isMulti ? 'none' : 'block';
    document.getElementById('multiPayerContainer').style.display = isMulti ? 'flex' : 'none';
  }

  renderSplitInputs(expenseToEdit = null) {
    const type = document.getElementById('expSplitType').value;
    const container = document.getElementById('splitMembersInputsContainer');
    const sym = this.getCurrencySymbol();

    const splitMap = {};
    if (expenseToEdit && expenseToEdit.splits) {
      expenseToEdit.splits.forEach(s => { splitMap[s.user_id] = s; });
    }

    if (type === 'equal') {
      container.innerHTML = `
        <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 4px;">Select who shares this expense equally:</div>
        <div style="display: flex; flex-wrap: wrap; gap: 8px;">
          ${this.activeGroupMembers.map(m => {
            const checked = !expenseToEdit || !!splitMap[m.user_id];
            return `
              <label style="font-size: 12px; display: inline-flex; align-items: center; gap: 4px; background: var(--bg-secondary); padding: 4px 8px; border-radius: 4px; border: 1px solid var(--border-color);">
                <input type="checkbox" class="split-user-chk" value="${m.user_id}" ${checked ? 'checked' : ''}> ${m.user_name}
              </label>
            `;
          }).join('')}
        </div>
      `;
    } else if (type === 'percentage') {
      container.innerHTML = this.activeGroupMembers.map(m => {
        const val = splitMap[m.user_id] ? splitMap[m.user_id].percentage : '';
        return `
          <div style="display: flex; justify-content: space-between; align-items: center; font-size: 12px;">
            <span>${m.user_name}</span>
            <div style="display: flex; align-items: center; gap: 4px;">
              <input type="number" step="0.1" min="0" max="100" placeholder="0.0" value="${val}" class="form-input split-percentage-input" data-user-id="${m.user_id}" style="max-width: 90px; padding: 4px 8px;"> %
            </div>
          </div>
        `;
      }).join('');
    } else if (type === 'exact') {
      container.innerHTML = this.activeGroupMembers.map(m => {
        const val = splitMap[m.user_id] ? splitMap[m.user_id].owed_amount : '';
        return `
          <div style="display: flex; justify-content: space-between; align-items: center; font-size: 12px;">
            <span>${m.user_name}</span>
            <div style="display: flex; align-items: center; gap: 4px;">
              ${sym} <input type="number" step="0.01" min="0" placeholder="0.00" value="${val}" class="form-input split-exact-input" data-user-id="${m.user_id}" style="max-width: 100px; padding: 4px 8px;">
            </div>
          </div>
        `;
      }).join('');
    } else if (type === 'shares') {
      container.innerHTML = this.activeGroupMembers.map(m => {
        const val = splitMap[m.user_id] ? (splitMap[m.user_id].shares || 1) : 1;
        return `
          <div style="display: flex; justify-content: space-between; align-items: center; font-size: 12px;">
            <span>${m.user_name}</span>
            <div style="display: flex; align-items: center; gap: 4px;">
              <input type="number" step="1" min="0" value="${val}" class="form-input split-shares-input" data-user-id="${m.user_id}" style="max-width: 80px; padding: 4px 8px;"> share(s)
            </div>
          </div>
        `;
      }).join('');
    }
  }

  async handleSaveExpense() {
    const editId = document.getElementById('expEditId').value;
    const title = document.getElementById('expTitle').value.trim();
    const amount = parseFloat(document.getElementById('expAmount').value);
    const category = document.getElementById('expCategory').value;
    const date = document.getElementById('expDate').value;
    const notes = document.getElementById('expNotes').value.trim();
    const splitType = document.getElementById('expSplitType').value;
    const isMultiPayer = document.getElementById('chkMultiPayer').checked;
    const isRecurring = document.getElementById('expRecurring').checked;
    const recurrenceInterval = isRecurring ? document.getElementById('expRecurrenceInterval').value : 'none';

    if (!title || isNaN(amount) || amount <= 0) {
      this.showToast('Please enter a valid title and positive amount.', 'danger');
      return;
    }

    // Build Payers
    let payers = [];
    if (!isMultiPayer) {
      const pUid = parseInt(document.getElementById('expSinglePayer').value);
      payers.push({ user_id: pUid, amount: amount });
    } else {
      document.querySelectorAll('.multi-payer-amount').forEach(inp => {
        const amt = parseFloat(inp.value) || 0;
        if (amt > 0) {
          payers.push({ user_id: parseInt(inp.dataset.userId), amount: amt });
        }
      });
      const totalPaid = payers.reduce((sum, p) => sum + p.amount, 0);
      if (Math.abs(totalPaid - amount) > 0.01) {
        this.showToast(`Payer amounts (${this.fmt(totalPaid)}) must sum to total (${this.fmt(amount)})`, 'danger');
        return;
      }
    }

    // Build Splits
    let splits = [];
    if (splitType === 'equal') {
      document.querySelectorAll('.split-user-chk:checked').forEach(chk => {
        splits.push({ user_id: parseInt(chk.value) });
      });
      if (splits.length === 0) {
        this.showToast('Select at least one participant to split with.', 'danger');
        return;
      }
    } else if (splitType === 'percentage') {
      let totalPct = 0;
      document.querySelectorAll('.split-percentage-input').forEach(inp => {
        const pct = parseFloat(inp.value) || 0;
        splits.push({ user_id: parseInt(inp.dataset.userId), percentage: pct });
        totalPct += pct;
      });
      if (Math.abs(totalPct - 100.0) > 0.01) {
        this.showToast(`Percentages must sum to 100%. Current sum: ${totalPct.toFixed(1)}%`, 'danger');
        return;
      }
    } else if (splitType === 'exact') {
      let totalExact = 0;
      document.querySelectorAll('.split-exact-input').forEach(inp => {
        const val = parseFloat(inp.value) || 0;
        splits.push({ user_id: parseInt(inp.dataset.userId), amount: val });
        totalExact += val;
      });
      if (Math.abs(totalExact - amount) > 0.01) {
        this.showToast(`Exact splits (${this.fmt(totalExact)}) must sum to total (${this.fmt(amount)})`, 'danger');
        return;
      }
    } else if (splitType === 'shares') {
      document.querySelectorAll('.split-shares-input').forEach(inp => {
        const s = parseFloat(inp.value) || 1;
        splits.push({ user_id: parseInt(inp.dataset.userId), shares: s });
      });
    }

    try {
      const url = editId ? `/api/expenses/${editId}` : `/api/groups/${this.activeGroupId}/expenses`;
      const method = editId ? 'PUT' : 'POST';
      const data = await this.apiFetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title,
          amount,
          category,
          date,
          notes,
          split_type: splitType,
          is_recurring: isRecurring,
          recurrence_interval: recurrenceInterval,
          payers,
          splits
        })
      });

      if (!data.success) {
        this.showToast(data.error || 'Failed to save expense', 'danger');
        return;
      }

      this.closeModals();
      this.showToast(editId ? `Expense '${title}' updated!` : `Expense '${title}' added!`);
      await this.selectGroup(this.activeGroupId);
    } catch (err) {
      console.error(err);
      this.showToast('Network error saving expense', 'danger');
    }
  }

  async deleteExpense(expenseId) {
    if (!confirm('Are you sure you want to delete this expense? Balances will be recalculated.')) return;
    try {
      const data = await this.apiFetch(`/api/expenses/${expenseId}`, { method: 'DELETE' });
      if (data.success) {
        this.showToast('Expense deleted.');
        await this.selectGroup(this.activeGroupId);
      }
    } catch (err) {
      this.showToast('Failed to delete expense', 'danger');
    }
  }

  // --------------------------------------------------------------------------
  // New Group, Join Group & Multi-User Auth Modals
  // --------------------------------------------------------------------------
  openNewGroupModal() {
    this.newGroupCustomNames = [];
    document.getElementById('newGroupName').value = '';
    document.getElementById('newGroupDesc').value = '';
    document.getElementById('newGroupPersonNameInput').value = '';

    const demoEmails = ['alice@example.com', 'bob@example.com', 'charlie@example.com', 'diana@example.com', 'ethan@example.com'];
    const isDemoUser = this.currentUser && demoEmails.includes((this.currentUser.email || '').toLowerCase());
    document.getElementById('newGroupCreatorName').value = (this.currentUser && !isDemoUser) ? this.currentUser.name : '';
    document.getElementById('chkFreshWorkspace').checked = isDemoUser;

    if (this.currentUser && this.currentUser.currency_code) {
      document.getElementById('newGroupCurrency').value = this.currentUser.currency_code;
    }
    this.renderNewGroupCustomChips();
    document.getElementById('modalNewGroup').classList.add('active');
  }

  addCustomMemberToNewGroup() {
    const inp = document.getElementById('newGroupPersonNameInput');
    const raw = (inp.value || '').trim();
    if (!raw) return;
    raw.split(',').forEach(part => {
      const name = part.trim();
      if (name && !this.newGroupCustomNames.includes(name)) {
        this.newGroupCustomNames.push(name);
      }
    });
    this.renderNewGroupCustomChips();
    inp.value = '';
  }

  removeCustomMemberFromNewGroup(idx) {
    this.newGroupCustomNames.splice(idx, 1);
    this.renderNewGroupCustomChips();
  }

  renderNewGroupCustomChips() {
    const el = document.getElementById('newGroupCustomMembersChips');
    el.innerHTML = this.newGroupCustomNames.map((name, idx) => `
      <span class="payer-pill" style="display: inline-flex; align-items: center; gap: 6px;">
        ${name}
        <span style="cursor: pointer;" onclick="window.app.removeCustomMemberFromNewGroup(${idx})">&times;</span>
      </span>
    `).join('');
  }

  async handleCreateGroup() {
    // Include any un-added text currently typed in the participants input
    this.addCustomMemberToNewGroup();

    const name = document.getElementById('newGroupName').value.trim();
    const creatorName = document.getElementById('newGroupCreatorName').value.trim();
    const freshWorkspace = document.getElementById('chkFreshWorkspace').checked;
    const category = document.getElementById('newGroupCategory').value;
    const currency = document.getElementById('newGroupCurrency').value;
    const desc = document.getElementById('newGroupDesc').value.trim();

    if (!name) return;

    try {
      const data = await this.apiFetch('/api/groups', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name,
          category,
          currency,
          description: desc,
          creator_name: creatorName,
          fresh_workspace: freshWorkspace,
          new_member_names: this.newGroupCustomNames
        })
      });
      if (data.success) {
        this.closeModals();
        if (data.user) this.currentUser = data.user;
        this.showToast(`Group '${name}' created! Invite code: ${data.group.invite_code}`);
        const groupsData = await this.apiFetch('/api/groups');
        this.groups = groupsData.groups || [];
        this.renderGroupSelector();
        await this.selectGroup(data.group.id);
      }
    } catch (err) {
      this.showToast('Failed to create group', 'danger');
    }
  }

  async handleDeleteActiveGroup() {
    if (!this.activeGroupId) return;
    if (!confirm('Delete this entire group and all its expenses?')) return;
    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}`, { method: 'DELETE' });
      if (data.success) {
        this.showToast('Group deleted.');
        await this.loadInitialData();
      }
    } catch (err) {
      this.showToast('Failed to delete group', 'danger');
    }
  }

  async handleJoinGroup() {
    const code = document.getElementById('joinGroupCodeInput').value.trim().toUpperCase();
    if (!code) return;
    try {
      const data = await this.apiFetch('/api/groups/join', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ invite_code: code })
      });
      if (!data.success) {
        this.showToast(data.error || 'Could not join group', 'danger');
        return;
      }
      this.closeModals();
      this.showToast(`Joined '${data.group.name}'!`);
      const groupsData = await this.apiFetch('/api/groups');
      if (groupsData.success) {
        this.groups = groupsData.groups;
        this.renderGroupSelector();
        await this.selectGroup(data.group.id);
      }
    } catch (err) {
      this.showToast('Failed to join group', 'danger');
    }
  }

  openAuthModal() {
    if (this.currentUser) {
      document.getElementById('profileNameInput').value = this.currentUser.name || '';
      document.getElementById('profileEmailInput').value = this.currentUser.email || '';
      document.getElementById('profileCurrencyInput').value = this.currentUser.currency_code || 'USD';
      this.switchAuthTab('profile');
    } else {
      this.switchAuthTab('signin');
    }
    document.getElementById('modalAuth').classList.add('active');
  }

  switchAuthTab(tab) {
    document.getElementById('authTabSignIn').classList.toggle('active', tab === 'signin');
    document.getElementById('authTabRegister').classList.toggle('active', tab === 'register');
    document.getElementById('authTabProfile').classList.toggle('active', tab === 'profile');

    document.getElementById('authSignInForm').style.display = tab === 'signin' ? 'block' : 'none';
    document.getElementById('authRegisterForm').style.display = tab === 'register' ? 'block' : 'none';
    document.getElementById('authProfileForm').style.display = tab === 'profile' ? 'block' : 'none';
  }

  async handleSignIn() {
    const email = document.getElementById('loginEmailInput').value.trim();
    const password = document.getElementById('loginPasswordInput').value;
    try {
      const data = await this.apiFetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      });
      if (!data.success) {
        this.showToast(data.error || 'Login failed', 'danger');
        return;
      }
      this.closeModals();
      this.showToast(`Signed in as ${data.user.name}`);
      await this.loadInitialData();
    } catch (err) {
      this.showToast('Login failed', 'danger');
    }
  }

  async handleRegister() {
    const name = document.getElementById('regNameInput').value.trim();
    const email = document.getElementById('regEmailInput').value.trim();
    const password = document.getElementById('regPasswordInput').value;
    const currency = document.getElementById('regCurrencyInput').value;
    try {
      const data = await this.apiFetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, password, currency })
      });
      if (!data.success) {
        this.showToast(data.error || 'Registration failed', 'danger');
        return;
      }
      this.closeModals();
      this.showToast(`Account created! Welcome, ${data.user.name}`);
      await this.loadInitialData();
    } catch (err) {
      this.showToast('Registration failed', 'danger');
    }
  }

  async handleUpdateProfile() {
    const name = document.getElementById('profileNameInput').value.trim();
    const currency_code = document.getElementById('profileCurrencyInput').value;
    try {
      const data = await this.apiFetch('/api/auth/profile', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, currency_code })
      });
      if (data.success) {
        this.currentUser = data.user;
        this.closeModals();
        this.showToast('Profile updated!');
        await this.loadInitialData();
      }
    } catch (err) {
      this.showToast('Failed to update profile', 'danger');
    }
  }

  async handleLogout() {
    await this.apiFetch('/api/auth/logout', { method: 'POST' });
    this.currentUser = null;
    this.closeModals();
    this.showToast('Logged out.');
    this.openAuthModal();
  }

  async recordSettlementPayment(payerName, receiverName, amount) {
    if (!confirm(`Confirm that ${payerName} paid ${receiverName} ${this.fmt(amount)}?`)) return;

    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/settlements/record`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          payer_name: payerName,
          receiver_name: receiverName,
          amount: amount,
          notes: 'Settled via Debt Minimizer plan'
        })
      });
      if (data.success) {
        this.showToast(data.message);
        await this.selectGroup(this.activeGroupId);
      } else {
        this.showToast(data.error || 'Failed to record payment', 'danger');
      }
    } catch (err) {
      this.showToast('Error recording payment', 'danger');
    }
  }

  // --------------------------------------------------------------------------
  // AI Financial Copilot Drawer
  // --------------------------------------------------------------------------
  toggleCopilot(forceState = null) {
    const drawer = document.getElementById('copilotDrawer');
    if (!drawer) return;
    const isOpen = forceState === null ? !drawer.classList.contains('open') : !!forceState;
    drawer.classList.toggle('open', isOpen);
    if (isOpen) {
      this.updateCopilotStatusBanner();
      const inp = document.getElementById('copilotInput');
      if (inp) setTimeout(() => inp.focus(), 180);
    }
  }

  updateCopilotStatusBanner() {
    const card = document.getElementById('copilotStatusCard');
    if (!card) return;
    card.classList.remove('debtor', 'creditor');

    if (!this.activeGroup || !this.balanceData) {
      card.innerHTML = `
        <div class="copilot-status-heading">No Active Group</div>
        <div>Click <strong>+ New Group</strong> to start a workspace, or select a group from the sidebar.</div>
      `;
      return;
    }

    const curName = (this.currentUser && this.currentUser.name) || 'Active Member';
    const mb = this.currentUser
      ? this.balanceData.member_balances.find(m => m.user_id === this.currentUser.id)
      : null;

    if (!mb) {
      card.innerHTML = `
        <div class="copilot-status-heading">Viewing ${this.activeGroup.name}</div>
        <div>You are viewing as <strong>${curName}</strong>. Switch member persona in the sidebar or add yourself to participate.</div>
      `;
      return;
    }

    const plan = (this.optimizationResult && this.optimizationResult.result && this.optimizationResult.result.settlement_plan) || [];
    const bal = mb.net_balance;

    if (this.expenses && this.expenses.length === 0) {
      card.innerHTML = `
        <div class="copilot-status-heading">Next Step for ${curName}</div>
        <div>No expenses logged in <strong>${this.activeGroup.name}</strong> yet. Click <strong>+ Add Expense</strong> to log the first bill.</div>
      `;
    } else if (bal < -0.01) {
      card.classList.add('debtor');
      const myPays = plan.filter(s => s.sender === curName);
      const summary = myPays.length
        ? myPays.map(s => `Pay <strong>${s.receiver}</strong> ${this.fmt(s.amount)}`).join(' &bull; ')
        : `Net debt: ${this.fmt(Math.abs(bal))}`;
      card.innerHTML = `
        <div class="copilot-status-heading">Action Required &bull; ${curName}</div>
        <div>${summary}. Go to <strong>Settlements</strong> to mark paid.</div>
      `;
    } else if (bal > 0.01) {
      card.classList.add('creditor');
      const myRecs = plan.filter(s => s.receiver === curName);
      const summary = myRecs.length
        ? myRecs.map(s => `Collect ${this.fmt(s.amount)} from <strong>${s.sender}</strong>`).join(' &bull; ')
        : `Net receivable: +${this.fmt(bal)}`;
      card.innerHTML = `
        <div class="copilot-status-heading">Net Creditor &bull; ${curName}</div>
        <div>${summary}.</div>
      `;
    } else {
      card.innerHTML = `
        <div class="copilot-status-heading">All Squared Up &bull; ${curName}</div>
        <div>Your balance is <strong>${this.fmt(0)}</strong>. You have no pending payments in this group.</div>
      `;
    }
  }

  _formatCopilotMarkdown(text) {
    const escaped = String(text || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
    return escaped.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  }

  handleCopilotAction(act) {
    if (!act) return;
    if (act.tab) {
      this.switchTab(act.tab);
      if (window.innerWidth <= 900) this.toggleCopilot(false);
    } else if (act.action === 'add_expense') {
      this.openAddExpenseModal();
    } else if (act.action === 'new_group') {
      this.openNewGroupModal();
    } else if (act.action === 'export_report') {
      const btn = document.getElementById('exportReportBtn');
      if (btn) btn.click();
    }
  }

  appendCopilotMessage(role, text, actions = []) {
    const container = document.getElementById('copilotMessages');
    if (!container) return null;

    const msgDiv = document.createElement('div');
    msgDiv.className = `copilot-msg ${role}`;
    msgDiv.innerHTML = this._formatCopilotMarkdown(text);

    if (actions && actions.length > 0) {
      const row = document.createElement('div');
      row.className = 'copilot-actions-row';
      actions.forEach(act => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'copilot-action-btn';
        btn.textContent = act.label;
        btn.addEventListener('click', () => this.handleCopilotAction(act));
        row.appendChild(btn);
      });
      msgDiv.appendChild(row);
    }

    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
    return msgDiv;
  }

  async sendCopilotMessage(customText = null) {
    const input = document.getElementById('copilotInput');
    const question = (customText !== null ? customText : (input ? input.value : '')).trim();
    if (!question) return;
    if (customText === null && input) input.value = '';

    this.toggleCopilot(true);
    this.appendCopilotMessage('user', question);

    if (!this.activeGroupId) {
      this.appendCopilotMessage(
        'assistant',
        'No active group is selected yet. Click **+ New Group** in the left sidebar to create one with your participants.',
        [{ label: 'Add Group', action: 'new_group' }]
      );
      return;
    }

    const sendBtn = document.getElementById('copilotSendBtn');
    if (sendBtn) sendBtn.disabled = true;

    try {
      const data = await this.apiFetch(`/api/groups/${this.activeGroupId}/copilot`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question,
          user_id: this.currentUser ? this.currentUser.id : null
        })
      });
      if (data.success) {
        this.appendCopilotMessage('assistant', data.reply, data.actions || []);
      } else {
        this.appendCopilotMessage('assistant', data.error || 'Could not analyze that right now.');
      }
    } catch (err) {
      this.appendCopilotMessage('assistant', 'Connection error while contacting Copilot.');
    } finally {
      if (sendBtn) sendBtn.disabled = false;
    }
  }

  showToast(message, type = 'success') {
    let container = document.getElementById('toastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toastContainer';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = 'toast';
    const borderColor = type === 'danger' ? '#f43f5e' : (type === 'warning' ? '#f59e0b' : '#10b981');
    toast.style.borderColor = borderColor;
    toast.innerHTML = `<span>${message}</span>`;

    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3200);
  }
}

// Global bootstrap
window.addEventListener('DOMContentLoaded', () => {
  window.app = new CashFlowMasterApp();
});
