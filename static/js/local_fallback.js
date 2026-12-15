/**
 * Browser-Side DSA & State Fallback Engine
 * Automatically activates ONLY when opened via static Live Server (Go Live)
 * while the Python Flask backend (127.0.0.1:5000) is offline.
 * Implements real integer-cent splitting, Max-Heap, Ordered Multiset, and Bitmask DP.
 */

class LocalMaxHeap {
  constructor() {
    this._heap = [];
  }
  size() { return this._heap.length; }
  isEmpty() { return this._heap.length === 0; }
  push(key, value) {
    this._heap.push({ key, value });
    this._siftUp(this._heap.length - 1);
  }
  pop() {
    if (this._heap.length === 0) return null;
    if (this._heap.length === 1) return this._heap.pop();
    const root = this._heap[0];
    this._heap[0] = this._heap.pop();
    this._siftDown(0);
    return root;
  }
  _siftUp(idx) {
    let curr = idx;
    while (curr > 0) {
      const p = Math.floor((curr - 1) / 2);
      if (this._heap[curr].key > this._heap[p].key) {
        [this._heap[curr], this._heap[p]] = [this._heap[p], this._heap[curr]];
        curr = p;
      } else break;
    }
  }
  _siftDown(idx) {
    let curr = idx;
    const n = this._heap.length;
    while (true) {
      let largest = curr;
      const left = 2 * curr + 1;
      const right = 2 * curr + 2;
      if (left < n && this._heap[left].key > this._heap[largest].key) largest = left;
      if (right < n && this._heap[right].key > this._heap[largest].key) largest = right;
      if (largest !== curr) {
        [this._heap[curr], this._heap[largest]] = [this._heap[largest], this._heap[curr]];
        curr = largest;
      } else break;
    }
  }
  toList() {
    return this._heap.map((node, i) => ({
      index: i,
      key: node.key,
      amount: Math.round(node.key) / 100,
      name: String(node.value)
    }));
  }
}

class LocalFallbackBackend {
  constructor() {
    this.storageKey = 'cfm_local_fallback_v1';
    this.state = this._loadOrSeed();
  }

  _toCents(amt) {
    return Math.round(Number(amt) * 100);
  }

  _fromCents(cents) {
    return Math.round(cents) / 100;
  }

  _loadOrSeed() {
    try {
      const saved = localStorage.getItem(this.storageKey);
      if (saved) {
        return JSON.parse(saved);
      }
    } catch (_) {}

    const seed = {
      currentUserId: 1,
      nextGroupId: 3,
      nextUserId: 6,
      nextExpenseId: 6,
      nextSettlementId: 1,
      nextLogId: 6,
      users: [
        { id: 1, name: 'Alice Johnson', email: 'alice@example.com', currency_code: 'USD', is_guest: false },
        { id: 2, name: 'Bob Smith', email: 'bob@example.com', currency_code: 'USD', is_guest: false },
        { id: 3, name: 'Charlie Brown', email: 'charlie@example.com', currency_code: 'USD', is_guest: false },
        { id: 4, name: 'Diana Prince', email: 'diana@example.com', currency_code: 'USD', is_guest: false },
        { id: 5, name: 'Ethan Hunt', email: 'ethan@example.com', currency_code: 'USD', is_guest: false }
      ],
      groups: [
        {
          id: 1,
          name: 'Goa Vacation Trip',
          description: '5 friends sharing flights, Airbnb, beach dinners, and water sports.',
          category: 'Trip',
          currency_code: 'USD',
          invite_code: 'CFM-GOA123',
          memberIds: [1, 2, 3, 4, 5]
        },
        {
          id: 2,
          name: 'Flat 402 Roommates',
          description: 'Monthly shared utility bills, groceries, and domestic supplies.',
          category: 'Home',
          currency_code: 'USD',
          invite_code: 'CFM-FLT402',
          memberIds: [1, 2, 3, 4]
        }
      ],
      expenses: [
        {
          id: 1,
          group_id: 1,
          title: 'Beach Villa Airbnb Rental',
          amount_cents: 50000,
          category: 'Accommodation',
          date: '2026-11-08',
          notes: '3-night stay at Candolim Villa with pool',
          split_type: 'equal',
          is_recurring: false,
          created_by_user_id: 1,
          payers: [
            { user_id: 1, amount_paid_cents: 30000 },
            { user_id: 2, amount_paid_cents: 20000 }
          ],
          splits: [1, 2, 3, 4, 5].map(uid => ({ user_id: uid, owed_amount_cents: 10000 }))
        },
        {
          id: 2,
          group_id: 1,
          title: "Fisherman's Wharf Seafood Dinner",
          amount_cents: 18000,
          category: 'Food',
          date: '2026-11-09',
          notes: 'Prawns, grilled fish, cocktails',
          split_type: 'equal',
          is_recurring: false,
          created_by_user_id: 3,
          payers: [{ user_id: 3, amount_paid_cents: 18000 }],
          splits: [1, 2, 3, 4].map(uid => ({ user_id: uid, owed_amount_cents: 4500 }))
        },
        {
          id: 3,
          group_id: 1,
          title: 'Scuba Diving & Jet Ski',
          amount_cents: 24000,
          category: 'Entertainment',
          date: '2026-11-10',
          notes: 'Grand Island scuba package',
          split_type: 'equal',
          is_recurring: false,
          created_by_user_id: 4,
          payers: [{ user_id: 4, amount_paid_cents: 24000 }],
          splits: [2, 4, 5].map(uid => ({ user_id: uid, owed_amount_cents: 8000 }))
        },
        {
          id: 4,
          group_id: 1,
          title: 'SUV Rental & Diesel',
          amount_cents: 15000,
          category: 'Transportation',
          date: '2026-11-11',
          notes: 'Self-drive SUV for 4 days',
          split_type: 'equal',
          is_recurring: false,
          created_by_user_id: 5,
          payers: [{ user_id: 5, amount_paid_cents: 15000 }],
          splits: [1, 2, 3, 4, 5].map(uid => ({ user_id: uid, owed_amount_cents: 3000 }))
        },
        {
          id: 5,
          group_id: 2,
          title: 'Gigabit Fiber Internet',
          amount_cents: 8000,
          category: 'Utilities',
          date: '2026-11-02',
          notes: 'Monthly recurring broadband',
          split_type: 'equal',
          is_recurring: true,
          created_by_user_id: 2,
          payers: [{ user_id: 2, amount_paid_cents: 8000 }],
          splits: [1, 2, 3, 4].map(uid => ({ user_id: uid, owed_amount_cents: 2000 }))
        }
      ],
      settlements: [],
      activityLogs: [
        { id: 1, group_id: 1, user_id: 1, details: "Added 'Beach Villa Airbnb Rental' ($500.00)", created_at: 'Nov 08, 2026' },
        { id: 2, group_id: 1, user_id: 3, details: "Added 'Fisherman's Wharf Seafood Dinner' ($180.00)", created_at: 'Nov 09, 2026' },
        { id: 3, group_id: 1, user_id: 4, details: "Added 'Scuba Diving & Jet Ski' ($240.00)", created_at: 'Nov 10, 2026' },
        { id: 4, group_id: 1, user_id: 5, details: "Added 'SUV Rental & Diesel' ($150.00)", created_at: 'Nov 11, 2026' }
      ]
    };
    this._save(seed);
    return seed;
  }

  _save(state = this.state) {
    try {
      localStorage.setItem(this.storageKey, JSON.stringify(state));
    } catch (_) {}
  }

  _userMap() {
    const map = {};
    this.state.users.forEach(u => { map[u.id] = u; });
    return map;
  }

  _formatExpense(e) {
    const uMap = this._userMap();
    return {
      id: e.id,
      group_id: e.group_id,
      title: e.title,
      amount: this._fromCents(e.amount_cents),
      amount_cents: e.amount_cents,
      currency: (this.state.groups.find(g => g.id === e.group_id) || {}).currency_code || 'USD',
      category: e.category,
      date: e.date,
      notes: e.notes || '',
      split_type: e.split_type,
      is_recurring: !!e.is_recurring,
      recurrence_interval: e.recurrence_interval || 'none',
      created_by: (uMap[e.created_by_user_id] || {}).name || 'Unknown',
      payers: e.payers.map(p => ({
        user_id: p.user_id,
        user_name: (uMap[p.user_id] || {}).name || `User ${p.user_id}`,
        amount_paid: this._fromCents(p.amount_paid_cents),
        amount_paid_cents: p.amount_paid_cents
      })),
      splits: e.splits.map(s => ({
        user_id: s.user_id,
        user_name: (uMap[s.user_id] || {}).name || `User ${s.user_id}`,
        owed_amount: this._fromCents(s.owed_amount_cents),
        owed_amount_cents: s.owed_amount_cents,
        percentage: s.percentage || 0,
        shares: s.shares || 1
      }))
    };
  }

  computeBalances(groupId) {
    const group = this.state.groups.find(g => g.id === groupId);
    if (!group) throw new Error('Group not found');
    const uMap = this._userMap();
    const userIds = [...group.memberIds];
    const paidMap = {};
    const owedMap = {};
    const userNameMap = {};
    userIds.forEach(uid => {
      paidMap[uid] = 0;
      owedMap[uid] = 0;
      userNameMap[uid] = (uMap[uid] || {}).name || `User ${uid}`;
    });

    const groupExpenses = this.state.expenses.filter(e => e.group_id === groupId);
    groupExpenses.forEach(exp => {
      exp.payers.forEach(p => { if (paidMap[p.user_id] !== undefined) paidMap[p.user_id] += p.amount_paid_cents; });
      exp.splits.forEach(s => { if (owedMap[s.user_id] !== undefined) owedMap[s.user_id] += s.owed_amount_cents; });
    });

    const completedSettlements = this.state.settlements.filter(s => s.group_id === groupId && s.status === 'completed');
    completedSettlements.forEach(st => {
      if (paidMap[st.payer_id] !== undefined) paidMap[st.payer_id] += st.amount_cents;
      if (owedMap[st.receiver_id] !== undefined) owedMap[st.receiver_id] += st.amount_cents;
    });

    const memberBalances = [];
    const creditors = [];
    const debtors = [];
    const settled = [];
    const netBalancesCents = {};

    userIds.forEach(uid => {
      const paid = paidMap[uid];
      const owed = owedMap[uid];
      const net = paid - owed;
      netBalancesCents[uid] = net;
      const status = net > 0 ? 'creditor' : (net < 0 ? 'debtor' : 'settled');
      const info = {
        user_id: uid,
        name: userNameMap[uid],
        total_paid: this._fromCents(paid),
        total_owed: this._fromCents(owed),
        net_balance: this._fromCents(net),
        net_balance_cents: net,
        status
      };
      memberBalances.push(info);
      if (status === 'creditor') creditors.push(info);
      else if (status === 'debtor') debtors.push(info);
      else settled.push(info);
    });

    // Build original pairwise graph links
    const pairBalance = {};
    const addEdge = (payerName, receiverName, cents) => {
      const key = `${payerName}|||${receiverName}`;
      pairBalance[key] = (pairBalance[key] || 0) + cents;
    };

    groupExpenses.forEach(exp => {
      if (exp.amount_cents <= 0) return;
      exp.payers.forEach(p => {
        const pName = userNameMap[p.user_id];
        const share = p.amount_paid_cents / exp.amount_cents;
        exp.splits.forEach(s => {
          if (s.user_id !== p.user_id) {
            const sName = userNameMap[s.user_id];
            const debtCents = Math.round(s.owed_amount_cents * share);
            if (debtCents > 0) addEdge(pName, sName, debtCents);
          }
        });
      });
    });

    completedSettlements.forEach(st => {
      addEdge(userNameMap[st.payer_id], userNameMap[st.receiver_id], st.amount_cents);
    });

    const visited = new Set();
    const links = [];
    Object.keys(pairBalance).forEach(key => {
      const [u, v] = key.split('|||');
      const canonical = [u, v].sort().join('|||');
      if (visited.has(canonical)) return;
      visited.add(canonical);
      const uv = pairBalance[`${u}|||${v}`] || 0;
      const vu = pairBalance[`${v}|||${u}`] || 0;
      const diff = uv - vu;
      if (diff > 0) {
        links.push({ id: `link-${links.length}`, source: v, target: u, amount: this._fromCents(diff), cents: diff });
      } else if (diff < 0) {
        links.push({ id: `link-${links.length}`, source: u, target: v, amount: this._fromCents(-diff), cents: -diff });
      }
    });

    const nodes = userIds.map(uid => {
      const name = userNameMap[uid];
      const cents = netBalancesCents[uid];
      return {
        id: name,
        label: name,
        net_balance: this._fromCents(cents),
        cents,
        group: cents > 0 ? 'creditor' : (cents < 0 ? 'debtor' : 'settled')
      };
    });

    const totalExpCents = groupExpenses.reduce((acc, e) => acc + e.amount_cents, 0);

    return {
      group_id: groupId,
      group_name: group.name,
      currency: group.currency_code,
      member_balances: memberBalances,
      creditors,
      debtors,
      settled,
      net_balances_cents: netBalancesCents,
      user_name_map: userNameMap,
      total_expenses_cents: totalExpCents,
      total_expenses: this._fromCents(totalExpCents),
      is_balanced: Object.values(netBalancesCents).reduce((a, b) => a + b, 0) === 0,
      original_graph_data: { nodes, links, total_nodes: nodes.length, total_links: links.length }
    };
  }

  runGreedy(vertices, nameToCents, origLinks) {
    const cHeap = new LocalMaxHeap();
    const dHeap = new LocalMaxHeap();
    vertices.forEach(name => {
      const c = nameToCents[name] || 0;
      if (c > 0) cHeap.push(c, name);
      else if (c < 0) dHeap.push(Math.abs(c), name);
    });

    const settlements = [];
    const steps = [{
      step_number: 1,
      action_type: 'initialize',
      description: `Initialized heaps: ${cHeap.size()} creditors and ${dHeap.size()} debtors identified.`,
      creditors_heap: cHeap.toList(),
      debtors_heap: dHeap.toList(),
      current_settlements: []
    }];

    while (!cHeap.isEmpty() && !dHeap.isEmpty()) {
      const cred = cHeap.pop();
      const debt = dHeap.pop();
      const settleCents = Math.min(cred.key, debt.key);
      const settleAmt = this._fromCents(settleCents);

      const tx = {
        sender: debt.value,
        receiver: cred.value,
        amount: settleAmt,
        step_number: settlements.length + 1
      };
      settlements.push(tx);

      const cRem = cred.key - settleCents;
      const dRem = debt.key - settleCents;
      if (cRem > 0) cHeap.push(cRem, cred.value);
      if (dRem > 0) dHeap.push(dRem, debt.value);

      steps.push({
        step_number: steps.length + 1,
        action_type: 'settle',
        description: `Selected Max Creditor '${cred.value}' (+$${this._fromCents(cred.key).toFixed(2)}) and Max Debtor '${debt.value}' (-$${this._fromCents(debt.key).toFixed(2)}). Settled $${settleAmt.toFixed(2)}.`,
        debtor: debt.value,
        creditor: cred.value,
        settled_amount: settleAmt,
        creditors_heap: cHeap.toList(),
        debtors_heap: dHeap.toList(),
        current_settlements: [...settlements]
      });
    }

    steps.push({
      step_number: steps.length + 1,
      action_type: 'complete',
      description: `All debts successfully settled in ${settlements.length} transactions! All balances are zero.`,
      creditors_heap: [],
      debtors_heap: [],
      current_settlements: [...settlements]
    });

    const origCount = origLinks.length;
    const optCount = settlements.length;
    const saved = Math.max(0, origCount - optCount);
    const pct = origCount > 0 ? Math.round((saved / origCount) * 1000) / 10 : 0;

    return {
      algorithm_name: 'Greedy Priority-Queue Minimizer',
      original_transactions_count: origCount,
      optimized_transactions_count: optCount,
      transactions_saved: saved,
      reduction_percentage: pct,
      total_optimized_cash_flow: settlements.reduce((a, b) => a + b.amount, 0),
      settlement_plan: settlements,
      steps
    };
  }

  runMultiset(vertices, nameToCents, origLinks) {
    const sim = { ...nameToCents };
    const settlements = [];
    const steps = [{
      step_number: 1,
      action_type: 'initialize_multiset',
      description: `Initialized balance multiset for ${vertices.length} participants.`,
      current_settlements: []
    }];

    // Phase 1: exact opposite matches
    const positives = vertices.filter(v => (sim[v] || 0) > 0);
    positives.forEach(cName => {
      const amt = sim[cName];
      if (amt <= 0) return;
      const dName = vertices.find(v => sim[v] === -amt);
      if (dName) {
        sim[cName] = 0;
        sim[dName] = 0;
        const settleAmt = this._fromCents(amt);
        settlements.push({ sender: dName, receiver: cName, amount: settleAmt, step_number: settlements.length + 1 });
        steps.push({
          step_number: steps.length + 1,
          action_type: 'symmetric_match',
          description: `Multiset Phase 1 (Exact Match): '${dName}' owes -$${settleAmt.toFixed(2)} and '${cName}' is owed +$${settleAmt.toFixed(2)}. Direct 1-to-1 settlement eliminates both.`,
          debtor: dName,
          creditor: cName,
          settled_amount: settleAmt,
          current_settlements: [...settlements]
        });
      }
    });

    // Phase 2: remaining sorted multiset sifting
    const posArr = vertices.filter(v => sim[v] > 0).map(v => ({ key: sim[v], name: v })).sort((a, b) => a.key - b.key);
    const negArr = vertices.filter(v => sim[v] < 0).map(v => ({ key: Math.abs(sim[v]), name: v })).sort((a, b) => a.key - b.key);

    while (posArr.length && negArr.length) {
      const cred = posArr.pop();
      const debt = negArr.pop();
      const settleCents = Math.min(cred.key, debt.key);
      const settleAmt = this._fromCents(settleCents);
      settlements.push({ sender: debt.name, receiver: cred.name, amount: settleAmt, step_number: settlements.length + 1 });
      if (cred.key > settleCents) {
        posArr.push({ key: cred.key - settleCents, name: cred.name });
        posArr.sort((a, b) => a.key - b.key);
      }
      if (debt.key > settleCents) {
        negArr.push({ key: debt.key - settleCents, name: debt.name });
        negArr.sort((a, b) => a.key - b.key);
      }
      steps.push({
        step_number: steps.length + 1,
        action_type: 'multiset_sift',
        description: `Multiset Phase 2: '${debt.name}' pays '${cred.name}' $${settleAmt.toFixed(2)}.`,
        debtor: debt.name,
        creditor: cred.name,
        settled_amount: settleAmt,
        current_settlements: [...settlements]
      });
    }

    steps.push({
      step_number: steps.length + 1,
      action_type: 'complete',
      description: `All debts resolved in ${settlements.length} transactions via Ordered Multiset Optimization.`,
      current_settlements: [...settlements]
    });

    const origCount = origLinks.length;
    const optCount = settlements.length;
    const saved = Math.max(0, origCount - optCount);
    const pct = origCount > 0 ? Math.round((saved / origCount) * 1000) / 10 : 0;

    return {
      algorithm_name: 'Ordered Multiset Settlement',
      original_transactions_count: origCount,
      optimized_transactions_count: optCount,
      transactions_saved: saved,
      reduction_percentage: pct,
      total_optimized_cash_flow: settlements.reduce((a, b) => a + b.amount, 0),
      settlement_plan: settlements,
      steps
    };
  }

  runOptimalDP(vertices, nameToCents, origLinks) {
    const active = vertices.filter(v => (nameToCents[v] || 0) !== 0);
    const M = active.length;
    if (M === 0 || M > 16) return this.runGreedy(vertices, nameToCents, origLinks);

    const totalMasks = 1 << M;
    const sumMask = new Int32Array(totalMasks);
    for (let i = 0; i < M; i++) sumMask[1 << i] = nameToCents[active[i]];
    for (let mask = 1; mask < totalMasks; mask++) {
      const low = mask & -mask;
      sumMask[mask] = sumMask[mask ^ low] + sumMask[low];
    }

    const dp = new Int32Array(totalMasks);
    for (let mask = 1; mask < totalMasks; mask++) {
      let best = 0;
      for (let i = 0; i < M; i++) {
        if ((mask >> i) & 1) {
          const prev = dp[mask ^ (1 << i)];
          if (prev > best) best = prev;
        }
      }
      if (sumMask[mask] === 0) best += 1;
      dp[mask] = best;
    }

    // Decompose into components
    const components = [];
    let rem = totalMasks - 1;
    while (rem > 0) {
      let foundSub = null;
      for (let sub = rem; sub > 0; sub = (sub - 1) & rem) {
        if (sumMask[sub] === 0 && dp[sub] + dp[rem ^ sub] === dp[rem]) {
          if (dp[sub] === 1) { foundSub = sub; break; }
          if (foundSub === null) foundSub = sub;
        }
      }
      if (foundSub === null) foundSub = rem;
      const members = [];
      for (let i = 0; i < M; i++) if ((foundSub >> i) & 1) members.push(active[i]);
      components.push(members);
      rem ^= foundSub;
    }

    const allSettlements = [];
    const steps = [];
    components.forEach((comp, cIdx) => {
      const compRes = this.runGreedy(comp, nameToCents, []);
      compRes.settlement_plan.forEach(s => {
        const tx = { sender: s.sender, receiver: s.receiver, amount: s.amount, step_number: allSettlements.length + 1 };
        allSettlements.push(tx);
        steps.push({
          step_number: steps.length + 1,
          action_type: 'settle_optimal_component',
          description: `Component ${cIdx + 1}/${components.length}: '${s.sender}' pays '${s.receiver}' $${s.amount.toFixed(2)}.`,
          debtor: s.sender,
          creditor: s.receiver,
          settled_amount: s.amount,
          current_settlements: [...allSettlements]
        });
      });
    });

    const origCount = origLinks.length;
    const optCount = allSettlements.length;
    const saved = Math.max(0, origCount - optCount);
    const pct = origCount > 0 ? Math.round((saved / origCount) * 1000) / 10 : 0;

    return {
      algorithm_name: 'Exact Optimal Bitmask DP',
      original_transactions_count: origCount,
      optimized_transactions_count: optCount,
      transactions_saved: saved,
      reduction_percentage: pct,
      total_optimized_cash_flow: allSettlements.reduce((a, b) => a + b.amount, 0),
      settlement_plan: allSettlements,
      steps
    };
  }

  handle(path, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const body = options.body ? JSON.parse(options.body) : {};

    if (path === '/api/auth/me') {
      const user = this.state.users.find(u => u.id === this.state.currentUserId) || this.state.users[0];
      return { success: true, authenticated: true, user };
    }
    if (path === '/api/users') {
      return { success: true, users: this.state.users };
    }
    if (path === '/api/auth/switch-demo-user' && method === 'POST') {
      const user = this.state.users.find(u => u.id === Number(body.user_id));
      if (!user) return { success: false, error: 'User not found' };
      this.state.currentUserId = user.id;
      this._save();
      return { success: true, user };
    }
    if (path === '/api/auth/register' && method === 'POST') {
      const email = String(body.email || '').trim().toLowerCase();
      const existing = this.state.users.find(u => u.email.toLowerCase() === email);
      if (existing && !existing.is_guest) return { success: false, error: 'Email already registered.' };
      const user = existing || { id: this.state.nextUserId++ };
      user.name = String(body.name || '').trim();
      user.email = email;
      user.currency_code = (body.currency || 'USD').toUpperCase();
      user.is_guest = false;
      if (!existing) this.state.users.push(user);
      this.state.currentUserId = user.id;
      this._save();
      return { success: true, user };
    }
    if (path === '/api/auth/login' && method === 'POST') {
      const email = String(body.email || '').trim().toLowerCase();
      const user = this.state.users.find(u => u.email.toLowerCase() === email);
      if (!user) return { success: false, error: 'Invalid email or password.' };
      this.state.currentUserId = user.id;
      this._save();
      return { success: true, user };
    }
    if (path === '/api/auth/profile' && method === 'PUT') {
      const user = this.state.users.find(u => u.id === this.state.currentUserId);
      if (!user) return { success: false, error: 'Not authenticated.' };
      if (body.name) user.name = String(body.name).trim();
      if (body.currency_code) user.currency_code = String(body.currency_code).toUpperCase();
      this._save();
      return { success: true, user };
    }
    if (path === '/api/auth/logout' && method === 'POST') {
      return { success: true };
    }
    if (path === '/api/groups' && method === 'GET') {
      const uid = this.state.currentUserId;
      const myGroups = this.state.groups.filter(g => g.memberIds.includes(uid));
      return {
        success: true,
        groups: myGroups.map(g => ({ ...g, members_count: g.memberIds.length }))
      };
    }
    if (path === '/api/groups' && method === 'POST') {
      const parsedNames = [];
      (body.new_member_names || []).forEach(raw => {
        String(raw || '').split(',').forEach(p => { if (p.trim()) parsedNames.push(p.trim()); });
      });

      let creatorName = String(body.creator_name || '').trim();
      const fresh = !!body.fresh_workspace;
      let activeUser = this.state.users.find(u => u.id === this.state.currentUserId);

      if (fresh && !creatorName) {
        creatorName = parsedNames.length ? parsedNames.shift() : 'Group Admin';
      }
      if (creatorName && (fresh || !activeUser || creatorName.toLowerCase() !== activeUser.name.toLowerCase())) {
        activeUser = {
          id: this.state.nextUserId++,
          name: creatorName,
          email: `guest-${this.state.nextUserId}@local.cfm`,
          currency_code: (body.currency || 'USD').toUpperCase(),
          is_guest: true
        };
        this.state.users.push(activeUser);
        this.state.currentUserId = activeUser.id;
      }

      const memberIds = new Set([this.state.currentUserId]);
      if (!fresh) (body.member_ids || []).forEach(id => memberIds.add(Number(id)));

      parsedNames.forEach(cleanName => {
        if (activeUser && cleanName.toLowerCase() === activeUser.name.toLowerCase()) return;
        const guest = {
          id: this.state.nextUserId++,
          name: cleanName,
          email: `guest-${this.state.nextUserId}@local.cfm`,
          currency_code: (body.currency || 'USD').toUpperCase(),
          is_guest: true
        };
        this.state.users.push(guest);
        memberIds.add(guest.id);
      });

      const newGroup = {
        id: this.state.nextGroupId++,
        name: body.name,
        description: body.description || '',
        category: body.category || 'Trip',
        currency_code: (body.currency || 'USD').toUpperCase(),
        invite_code: `CFM-${Math.random().toString(36).substring(2, 8).toUpperCase()}`,
        memberIds: Array.from(memberIds)
      };
      this.state.groups.push(newGroup);
      this._save();
      return { success: true, group: newGroup, user: activeUser };
    }
    if (path === '/api/groups/join' && method === 'POST') {
      const code = String(body.invite_code || '').trim().toUpperCase();
      const group = this.state.groups.find(g => (g.invite_code || '').toUpperCase() === code);
      if (!group) return { success: false, error: `No group found with code '${code}'.` };
      if (!group.memberIds.includes(this.state.currentUserId)) {
        group.memberIds.push(this.state.currentUserId);
        this._save();
      }
      return { success: true, group };
    }

    let match;
    if ((match = path.match(/^\/api\/groups\/(\d+)$/)) && method === 'DELETE') {
      const gid = Number(match[1]);
      this.state.groups = this.state.groups.filter(g => g.id !== gid);
      this.state.expenses = this.state.expenses.filter(e => e.group_id !== gid);
      this.state.settlements = this.state.settlements.filter(s => s.group_id !== gid);
      this._save();
      return { success: true };
    }
    if ((match = path.match(/^\/api\/groups\/(\d+)$/))) {
      const gid = Number(match[1]);
      const group = this.state.groups.find(g => g.id === gid);
      const uMap = this._userMap();
      const members = (group ? group.memberIds : []).map(uid => ({
        group_id: gid,
        user_id: uid,
        user_name: (uMap[uid] || {}).name || `User ${uid}`,
        user_email: (uMap[uid] || {}).email || '',
        role: uid === 1 ? 'admin' : 'member'
      }));
      return { success: true, group, members };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/members$/)) && method === 'POST') {
      const gid = Number(match[1]);
      const group = this.state.groups.find(g => g.id === gid);
      if (!group) return { success: false, error: 'Group not found' };
      let user = null;
      if (body.user_id) user = this.state.users.find(u => u.id === Number(body.user_id));
      else if (body.email) {
        user = this.state.users.find(u => u.email.toLowerCase() === String(body.email).trim().toLowerCase());
        if (!user) {
          const email = String(body.email).trim().toLowerCase();
          user = { id: this.state.nextUserId++, name: body.name || email.split('@')[0], email, currency_code: 'USD', is_guest: true };
          this.state.users.push(user);
        }
      } else if (body.name) {
        const cleanName = String(body.name).trim();
        user = { id: this.state.nextUserId++, name: cleanName, email: `guest-${this.state.nextUserId}@local.cfm`, currency_code: 'USD', is_guest: true };
        this.state.users.push(user);
      }
      if (!user) return { success: false, error: 'Name or email required.' };
      if (group.memberIds.includes(user.id)) return { success: false, error: `${user.name} is already in this group.` };
      group.memberIds.push(user.id);
      this._save();
      return { success: true, member: { group_id: gid, user_id: user.id, user_name: user.name, role: 'member' } };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/members\/(\d+)$/)) && method === 'DELETE') {
      const gid = Number(match[1]);
      const uid = Number(match[2]);
      const group = this.state.groups.find(g => g.id === gid);
      if (!group) return { success: false, error: 'Group not found' };
      const bal = this.computeBalances(gid);
      if ((bal.net_balances_cents[uid] || 0) !== 0) {
        return { success: false, error: 'Cannot remove member with unsettled balance.' };
      }
      group.memberIds = group.memberIds.filter(id => id !== uid);
      this._save();
      return { success: true };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/expenses$/))) {
      const gid = Number(match[1]);
      if (method === 'GET') {
        const list = this.state.expenses.filter(e => e.group_id === gid).slice().reverse().map(e => this._formatExpense(e));
        return { success: true, expenses: list };
      }
      if (method === 'POST') {
        const totalCents = this._toCents(body.amount);
        const payers = (body.payers || []).map(p => ({
          user_id: Number(p.user_id),
          amount_paid_cents: this._toCents(p.amount)
        }));
        let splits = [];
        const rawSplits = body.splits || [];
        if (body.split_type === 'equal') {
          const base = Math.floor(totalCents / rawSplits.length);
          const rem = totalCents % rawSplits.length;
          splits = rawSplits.map((s, i) => ({ user_id: Number(s.user_id), owed_amount_cents: base + (i < rem ? 1 : 0) }));
        } else if (body.split_type === 'percentage') {
          let acc = 0;
          splits = rawSplits.map(s => {
            const c = Math.round((totalCents * Number(s.percentage)) / 100);
            acc += c;
            return { user_id: Number(s.user_id), owed_amount_cents: c };
          });
          if (splits.length && acc !== totalCents) splits[0].owed_amount_cents += (totalCents - acc);
        } else if (body.split_type === 'exact') {
          splits = rawSplits.map(s => ({ user_id: Number(s.user_id), owed_amount_cents: this._toCents(s.amount) }));
        } else if (body.split_type === 'shares') {
          const totalShares = rawSplits.reduce((a, b) => a + Number(b.shares || 1), 0);
          let acc = 0;
          splits = rawSplits.map(s => {
            const c = Math.round((totalCents * Number(s.shares || 1)) / totalShares);
            acc += c;
            return { user_id: Number(s.user_id), owed_amount_cents: c };
          });
          if (splits.length && acc !== totalCents) splits[0].owed_amount_cents += (totalCents - acc);
        }

        const exp = {
          id: this.state.nextExpenseId++,
          group_id: gid,
          title: body.title,
          amount_cents: totalCents,
          category: body.category || 'Other',
          date: body.date || new Date().toISOString().slice(0, 10),
          notes: body.notes || '',
          split_type: body.split_type || 'equal',
          is_recurring: !!body.is_recurring,
          recurrence_interval: body.recurrence_interval || 'none',
          created_by_user_id: this.state.currentUserId,
          payers,
          splits
        };
        this.state.expenses.push(exp);
        this.state.activityLogs.unshift({
          id: this.state.nextLogId++,
          group_id: gid,
          user_id: this.state.currentUserId,
          details: `Added '${exp.title}' ($${this._fromCents(totalCents).toFixed(2)})`,
          created_at: 'Just now'
        });
        this._save();
        return { success: true, expense: this._formatExpense(exp) };
      }
    }

    if ((match = path.match(/^\/api\/expenses\/(\d+)$/)) && method === 'PUT') {
      const eid = Number(match[1]);
      const exp = this.state.expenses.find(e => e.id === eid);
      if (!exp) return { success: false, error: 'Expense not found' };
      const totalCents = this._toCents(body.amount);
      const payers = (body.payers || []).map(p => ({ user_id: Number(p.user_id), amount_paid_cents: this._toCents(p.amount) }));
      let splits = [];
      const rawSplits = body.splits || [];
      if (body.split_type === 'equal') {
        const base = Math.floor(totalCents / rawSplits.length);
        const rem = totalCents % rawSplits.length;
        splits = rawSplits.map((s, i) => ({ user_id: Number(s.user_id), owed_amount_cents: base + (i < rem ? 1 : 0) }));
      } else if (body.split_type === 'percentage') {
        let acc = 0;
        splits = rawSplits.map(s => { const c = Math.round((totalCents * Number(s.percentage)) / 100); acc += c; return { user_id: Number(s.user_id), owed_amount_cents: c, percentage: Number(s.percentage) }; });
        if (splits.length && acc !== totalCents) splits[0].owed_amount_cents += (totalCents - acc);
      } else if (body.split_type === 'exact') {
        splits = rawSplits.map(s => ({ user_id: Number(s.user_id), owed_amount_cents: this._toCents(s.amount) }));
      } else if (body.split_type === 'shares') {
        const totalShares = rawSplits.reduce((a, b) => a + Number(b.shares || 1), 0);
        let acc = 0;
        splits = rawSplits.map(s => { const c = Math.round((totalCents * Number(s.shares || 1)) / totalShares); acc += c; return { user_id: Number(s.user_id), owed_amount_cents: c, shares: Number(s.shares || 1) }; });
        if (splits.length && acc !== totalCents) splits[0].owed_amount_cents += (totalCents - acc);
      }
      exp.title = body.title;
      exp.amount_cents = totalCents;
      exp.category = body.category || 'Other';
      exp.date = body.date || exp.date;
      exp.notes = body.notes || '';
      exp.split_type = body.split_type || 'equal';
      exp.is_recurring = !!body.is_recurring;
      exp.recurrence_interval = body.recurrence_interval || 'none';
      exp.payers = payers;
      exp.splits = splits;
      this._save();
      return { success: true, expense: this._formatExpense(exp) };
    }

    if ((match = path.match(/^\/api\/expenses\/(\d+)$/)) && method === 'DELETE') {
      const eid = Number(match[1]);
      this.state.expenses = this.state.expenses.filter(e => e.id !== eid);
      this._save();
      return { success: true };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/balances$/))) {
      return { success: true, data: this.computeBalances(Number(match[1])) };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/optimize$/)) && method === 'POST') {
      const gid = Number(match[1]);
      const balData = this.computeBalances(gid);
      const vertices = Object.values(balData.user_name_map).sort();
      const nameToCents = {};
      Object.entries(balData.user_name_map).forEach(([uid, name]) => {
        nameToCents[name] = balData.net_balances_cents[uid];
      });
      const origLinks = balData.original_graph_data.links || [];
      const algo = body.algorithm || 'greedy_heap';
      let result;
      if (algo === 'exact_dp') result = this.runOptimalDP(vertices, nameToCents, origLinks);
      else if (algo === 'ordered_multiset') result = this.runMultiset(vertices, nameToCents, origLinks);
      else result = this.runGreedy(vertices, nameToCents, origLinks);

      const optNodes = vertices.map(name => {
        const cents = nameToCents[name] || 0;
        return {
          id: name,
          label: name,
          net_balance: this._fromCents(cents),
          cents,
          group: cents > 0 ? 'creditor' : (cents < 0 ? 'debtor' : 'settled')
        };
      });
      const optLinks = result.settlement_plan.map((s, idx) => ({
        id: `opt-link-${idx}`,
        source: s.sender,
        target: s.receiver,
        amount: s.amount,
        step_number: s.step_number
      }));
      return {
        success: true,
        algorithm_used: algo,
        result,
        graphs: {
          original: balData.original_graph_data,
          optimized: { nodes: optNodes, links: optLinks, total_nodes: optNodes.length, total_links: optLinks.length }
        },
        balance_data: balData
      };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/benchmark$/))) {
      const gid = Number(match[1]);
      const balData = this.computeBalances(gid);
      const vertices = Object.values(balData.user_name_map).sort();
      const nameToCents = {};
      Object.entries(balData.user_name_map).forEach(([uid, name]) => {
        nameToCents[name] = balData.net_balances_cents[uid];
      });
      const origLinks = balData.original_graph_data.links || [];

      const t0 = performance.now();
      const gRes = this.runGreedy(vertices, nameToCents, origLinks);
      const tGreedy = Math.max(1, Math.round((performance.now() - t0) * 1000));

      const t1 = performance.now();
      const mRes = this.runMultiset(vertices, nameToCents, origLinks);
      const tMulti = Math.max(1, Math.round((performance.now() - t1) * 1000));

      const t2 = performance.now();
      const oRes = this.runOptimalDP(vertices, nameToCents, origLinks);
      const tOpt = Math.max(1, Math.round((performance.now() - t2) * 1000));

      const comparison = [
        {
          id: 'greedy_heap',
          name: 'Algorithm 1: Greedy Max-Heap',
          data_structures: 'Binary Max-Heaps (Priority Queues)',
          transactions_count: gRes.optimized_transactions_count,
          execution_time_us: tGreedy,
          execution_time_ms: (tGreedy / 1000).toFixed(3),
          is_guaranteed_optimal: false,
          optimality_label: 'Heuristic (Upper Bound <= V - 1)',
          time_complexity: 'O(E + V log V)',
          space_complexity: 'O(V)',
          description: 'Pairs the largest creditor and largest debtor iteratively using custom binary max-heaps.'
        },
        {
          id: 'ordered_multiset',
          name: 'Algorithm 2: Ordered Multiset',
          data_structures: 'Sorted Balance Multiset + Frequency Map',
          transactions_count: mRes.optimized_transactions_count,
          execution_time_us: tMulti,
          execution_time_ms: (tMulti / 1000).toFixed(3),
          is_guaranteed_optimal: false,
          optimality_label: 'Heuristic with Symmetric Matching',
          time_complexity: 'O(E + V log V)',
          space_complexity: 'O(V)',
          description: 'First eliminates symmetric pairs (|C| = |D|) in O(1), then sifts remaining balances in sorted multiset.'
        },
        {
          id: 'exact_dp',
          name: 'Algorithm 3: Exact Bitmask DP',
          data_structures: 'Bitmask Dynamic Programming Table',
          transactions_count: oRes.optimized_transactions_count,
          execution_time_us: tOpt,
          execution_time_ms: (tOpt / 1000).toFixed(3),
          is_guaranteed_optimal: true,
          optimality_label: 'Globally Minimal (Provably Minimum)',
          time_complexity: 'O(V * 2^V)',
          space_complexity: 'O(2^V)',
          description: 'Partitions participants into the maximum number of zero-sum subsets K to achieve V - K.'
        }
      ];
      const minTx = Math.min(...comparison.map(c => c.transactions_count));
      const diffDetected = gRes.optimized_transactions_count > minTx;
      return {
        success: true,
        benchmark: {
          comparison,
          minimum_transactions_possible: minTx,
          difference_detected: diffDetected,
          insight: diffDetected
            ? `Greedy generated ${gRes.optimized_transactions_count} transactions while Exact Bitmask DP achieved ${minTx} transactions!`
            : `Both Greedy Heuristic and Exact Bitmask DP achieved ${minTx} transactions.`
        }
      };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/settlements$/))) {
      const gid = Number(match[1]);
      const uMap = this._userMap();
      const list = this.state.settlements.filter(s => s.group_id === gid).slice().reverse().map(s => ({
        ...s,
        payer_name: (uMap[s.payer_id] || {}).name || 'Unknown',
        receiver_name: (uMap[s.receiver_id] || {}).name || 'Unknown',
        amount: this._fromCents(s.amount_cents)
      }));
      return { success: true, settlements: list };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/settlements\/record$/)) && method === 'POST') {
      const gid = Number(match[1]);
      const payer = this.state.users.find(u => u.name === body.payer_name || u.id === body.payer_id);
      const receiver = this.state.users.find(u => u.name === body.receiver_name || u.id === body.receiver_id);
      if (!payer || !receiver) return { success: false, error: 'Users not found' };

      const st = {
        id: this.state.nextSettlementId++,
        group_id: gid,
        payer_id: payer.id,
        receiver_id: receiver.id,
        amount_cents: this._toCents(body.amount),
        status: 'completed',
        settled_at: new Date().toISOString().slice(0, 16).replace('T', ' '),
        notes: body.notes || 'Settlement Payment'
      };
      this.state.settlements.push(st);
      this.state.activityLogs.unshift({
        id: this.state.nextLogId++,
        group_id: gid,
        user_id: payer.id,
        details: `${payer.name} paid ${receiver.name} $${Number(body.amount).toFixed(2)}`,
        created_at: 'Just now'
      });
      this._save();
      return { success: true, settlement: st, message: `Settlement of $${Number(body.amount).toFixed(2)} recorded.` };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/activity$/))) {
      const gid = Number(match[1]);
      const uMap = this._userMap();
      const activity = this.state.activityLogs
        .filter(l => l.group_id === gid)
        .map(l => ({ ...l, user_name: (uMap[l.user_id] || {}).name || 'System' }));
      return { success: true, activity };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/analytics$/))) {
      const gid = Number(match[1]);
      const exps = this.state.expenses.filter(e => e.group_id === gid);
      const catTotals = {};
      let sumAll = 0;
      exps.forEach(e => {
        catTotals[e.category] = (catTotals[e.category] || 0) + e.amount_cents;
        sumAll += e.amount_cents;
      });
      const category_data = Object.entries(catTotals)
        .sort((a, b) => b[1] - a[1])
        .map(([cat, cents]) => ({
          category: cat,
          amount: this._fromCents(cents),
          percentage: sumAll ? Math.round((cents / sumAll) * 1000) / 10 : 0
        }));
      return { success: true, category_data, monthly_data: [], contribution_data: [] };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/export-report$/))) {
      const gid = Number(match[1]);
      const balData = this.computeBalances(gid);
      const lines = [
        `# Financial Settlement Report: ${balData.group_name}`,
        `Total Group Expenditure: $${balData.total_expenses.toFixed(2)}`,
        '',
        '## Member Balances',
        ...balData.member_balances.map(m => `- ${m.name}: ${m.net_balance >= 0 ? '+' : ''}$${m.net_balance.toFixed(2)} (${m.status})`)
      ];
      return { success: true, markdown: lines.join('\n') };
    }

    if ((match = path.match(/^\/api\/groups\/(\d+)\/copilot$/)) && method === 'POST') {
      const gid = Number(match[1]);
      const balData = this.computeBalances(gid);
      const userId = body.user_id ? Number(body.user_id) : (balData.member_balances[0] ? balData.member_balances[0].user_id : null);
      const curMember = balData.member_balances.find(m => m.user_id === userId) || balData.member_balances[0];
      const memberMap = balData.user_name_map;
      const vertices = Object.keys(memberMap).sort((a, b) => Number(a) - Number(b)).map(uid => memberMap[uid]);
      const nameToCents = {};
      Object.keys(memberMap).forEach(uid => {
        nameToCents[memberMap[uid]] = balData.net_balances_cents[uid];
      });
      const greedyRes = this.runGreedy(vertices, nameToCents, balData.original_graph_data.links);
      const q = (body.question || '').toLowerCase().trim();
      const exps = this.state.expenses.filter(e => e.group_id === gid);

      const curName = curMember ? curMember.name : 'You';
      const curNet = curMember ? curMember.net_balance : 0;
      const actions = [];
      let reply = '';

      if (q.includes('algorithm') || q.includes('greedy') || q.includes('heap') || q.includes('multiset') || q.includes('dp') || q.includes('compare') || q.includes('dsa')) {
        reply =
          `**DSA Engine Analysis — ${balData.group_name}:**\n` +
          `• **Original Direct Edges:** ${balData.original_graph_data.total_links} pairwise debt edge(s)\n` +
          `• **Greedy Max-Heap:** ${greedyRes.settlement_plan.length} transfer(s) using two binary max-heaps (O(E + V log V))\n` +
          `• **Ordered Multiset:** Matches duplicate balances cleanly using sorted multiset buckets\n` +
          `• **Exact Bitmask DP:** Finds zero-sum subsets to guarantee the mathematical minimum transfers (switch to Flask mode for C++/Python microsecond benchmark).\n\n` +
          `**Recommendation:** Use the Algorithm Studio tab to step through every heap pop and push live.`;
        actions.push({ label: 'Open Algorithm Studio', tab: 'tab-studio' });
        actions.push({ label: 'Compare Graph', tab: 'tab-visualizer' });
      } else if (q.includes('spend') || q.includes('category') || q.includes('where') || q.includes('analytics') || q.includes('most')) {
        const catTotals = {};
        exps.forEach(e => { catTotals[e.category] = (catTotals[e.category] || 0) + e.amount_cents; });
        const sortedCats = Object.entries(catTotals).sort((a, b) => b[1] - a[1]);
        const topLine = sortedCats.length
          ? sortedCats.slice(0, 3).map(([c, cents]) => `${c} ($${this._fromCents(cents).toFixed(2)})`).join(', ')
          : 'No expenses logged yet.';
        reply =
          `**Spending Breakdown — ${balData.group_name}:**\n` +
          `• **Total Expenses:** ${exps.length} item(s) totaling $${balData.total_expenses.toFixed(2)}\n` +
          `• **Top Categories:** ${topLine}\n\n` +
          `Inspect full contribution charts in the Overview dashboard or review receipts in Expenses.`;
        actions.push({ label: 'View Expenses', tab: 'tab-expenses' });
        actions.push({ label: 'Add Expense', action: 'add_expense' });
      } else if (q.includes('how') || q.includes('guide') || q.includes('help') || q.includes('use')) {
        reply =
          `**Quick Workflow Guide:**\n` +
          `1. **Create a Fresh Workspace:** Click "+ New Group" in the sidebar and enter your own custom participants.\n` +
          `2. **Log Shared Bills:** Click "Add Expense" to split equally, by percentage, exact amounts, or weights.\n` +
          `3. **Minimize Debts:** Open "Debt Graph" or "Algorithm Studio" to watch Max-Heaps collapse circular debts.\n` +
          `4. **Settle Up:** Confirm payments inside "Settlements" to zero out member balances.`;
        actions.push({ label: 'Add Expense', action: 'add_expense' });
        actions.push({ label: 'Open Settlements', tab: 'tab-settlements' });
      } else {
        const myTransfers = greedyRes.settlement_plan.filter(s => s.sender === curName || s.receiver === curName);
        if (exps.length === 0) {
          reply =
            `This group has **${balData.member_balances.length} member(s)** and **0 expenses** so far.\n\n` +
            `**What to do next as ${curName}:** Click **Add Expense** to record your first shared bill, then check Settlements.`;
          actions.push({ label: 'Add Expense', action: 'add_expense' });
        } else if (Math.abs(curNet) < 0.01) {
          reply =
            `**Status for ${curName}:** You are **completely settled** ($0.00 net balance).\n` +
            `The remaining group members need **${greedyRes.settlement_plan.length} optimized transfer(s)** to clear all balances.`;
          actions.push({ label: 'Open Settlements', tab: 'tab-settlements' });
          actions.push({ label: 'View Debt Graph', tab: 'tab-visualizer' });
        } else if (curNet < 0) {
          const payLines = myTransfers
            .filter(s => s.sender === curName)
            .map(s => `• Pay **${s.receiver}** **$${s.amount.toFixed(2)}**`);
          reply =
            `**Action Required for ${curName}:** You owe **$${Math.abs(curNet).toFixed(2)}** net.\n\n` +
            `**Optimized Plan for You:**\n` +
            (payLines.length ? payLines.join('\n') : '• Check Settlements tab for details.') +
            `\n\nOnce paid, click **Record Paid** in Settlements to update the ledger.`;
          actions.push({ label: 'Open Settlements', tab: 'tab-settlements' });
          actions.push({ label: 'View Debt Graph', tab: 'tab-visualizer' });
        } else {
          const recLines = myTransfers
            .filter(s => s.receiver === curName)
            .map(s => `• Expect **$${s.amount.toFixed(2)}** from **${s.sender}**`);
          reply =
            `**Status for ${curName}:** You are a **Net Creditor** (+$${curNet.toFixed(2)} receivable).\n\n` +
            `**Incoming Transfers:**\n` +
            (recLines.length ? recLines.join('\n') : '• Check Settlements tab for details.') +
            `\n\nConfirm receipt under Settlements once transferred.`;
          actions.push({ label: 'Open Settlements', tab: 'tab-settlements' });
          actions.push({ label: 'Add Expense', action: 'add_expense' });
        }
      }

      return { success: true, reply, actions, source: 'local-copilot' };
    }

    return { success: false, error: 'Unsupported endpoint in offline mode' };
  }
}

window.LocalFallbackBackend = LocalFallbackBackend;
