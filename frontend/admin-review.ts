type Update = { key: string; status: string; status_label: string; reviewed_by: string };
type DecisionResponse = { message?: string; error?: string; updated?: Update[]; counts?: Record<string, number> };

// Saves review decisions without reloading, so the reviewer keeps their place in the list.
export function mountReviewQueue(root: HTMLElement): void {
  const bulkForm = root.querySelector<HTMLFormElement>('#bulk-form');
  const statusEl = root.querySelector<HTMLElement>('[data-review-status]');
  const selectAll = root.querySelector<HTMLInputElement>('[data-select-all]');
  const countEl = root.querySelector<HTMLElement>('[data-selected-count]');
  const rows = () => Array.from(root.querySelectorAll<HTMLElement>('.review-row'));
  const boxes = () => Array.from(root.querySelectorAll<HTMLInputElement>('.review-select'));
  let lastClicked = -1;
  let busy = false;

  const announce = (text: string, isError = false) => {
    if (!statusEl) return;
    statusEl.hidden = false;
    statusEl.textContent = text;
    statusEl.classList.toggle('is-error', isError);
  };

  const refreshSelection = () => {
    const all = boxes();
    const selected = all.filter(box => box.checked);
    if (countEl) countEl.textContent = String(selected.length);
    root.querySelectorAll<HTMLButtonElement>('[data-bulk]').forEach(button => { button.disabled = selected.length === 0 || busy; });
    if (selectAll) {
      selectAll.checked = all.length > 0 && selected.length === all.length;
      selectAll.indeterminate = selected.length > 0 && selected.length < all.length;
    }
    all.forEach(box => box.closest('.review-row')?.classList.toggle('is-selected', box.checked));
  };

  const applyUpdate = (update: Update) => {
    const row = rows().find(r => r.dataset.row === update.key);
    if (!row) return;
    row.dataset.status = update.status;
    const label = row.querySelector<HTMLElement>('[data-row-status]');
    if (label) label.textContent = update.reviewed_by ? `${update.status_label} · ${update.reviewed_by}` : update.status_label;
    // Rows that left the current tab stay visible but dimmed, so an undo is one click away.
    const filter = root.dataset.filterStatus ?? 'candidate';
    row.classList.toggle('is-done', filter !== 'all' && update.status !== filter);
    const box = row.querySelector<HTMLInputElement>('.review-select');
    if (box) box.checked = false;
  };

  const send = async (form: HTMLFormElement, submitter: HTMLButtonElement | null) => {
    if (busy) return;
    const data = new FormData(form);
    if (submitter?.name) data.set(submitter.name, submitter.value);
    if (!data.getAll('item').length) { announce('Select at least one connection.', true); return; }
    busy = true;
    root.classList.add('is-busy');
    refreshSelection();
    try {
      const response = await fetch(form.action || location.href, {
        method: 'POST', body: data, credentials: 'same-origin', headers: { Accept: 'application/json' },
      });
      const result = (await response.json().catch(() => ({}))) as DecisionResponse;
      if (!response.ok) { announce(result.error ?? 'Could not save. Reload the page and try again.', true); return; }
      result.updated?.forEach(applyUpdate);
      Object.entries(result.counts ?? {}).forEach(([key, value]) => {
        root.querySelectorAll<HTMLElement>(`[data-status-count="${key}"]`).forEach(el => { el.textContent = String(value); });
      });
      announce(result.message ?? 'Saved.');
    } catch {
      announce('Network error. Nothing was saved.', true);
    } finally {
      busy = false;
      root.classList.remove('is-busy');
      refreshSelection();
    }
  };

  root.addEventListener('submit', event => {
    const form = event.target as HTMLFormElement;
    if (form.method.toLowerCase() !== 'post' || form.closest('.admin-toolbar') || form.hasAttribute('data-native-submit')) return;
    event.preventDefault();
    void send(form, (event as SubmitEvent).submitter as HTMLButtonElement | null);
  });

  // Shift-click selects a range of rows.
  root.addEventListener('click', event => {
    const box = event.target as HTMLElement;
    if (!(box instanceof HTMLInputElement) || !box.classList.contains('review-select')) return;
    const all = boxes();
    const index = all.indexOf(box);
    if (event.shiftKey && lastClicked >= 0) {
      const [from, to] = [Math.min(lastClicked, index), Math.max(lastClicked, index)];
      all.slice(from, to + 1).forEach(b => { b.checked = box.checked; });
    }
    lastClicked = index;
    refreshSelection();
  });

  selectAll?.addEventListener('change', () => {
    boxes().forEach(box => { box.checked = selectAll.checked; });
    refreshSelection();
  });

  // Changing a filter applies it straight away.
  root.querySelectorAll<HTMLSelectElement>('[data-review-filters] select').forEach(select => {
    select.addEventListener('change', () => select.form?.requestSubmit());
  });

  const focused = () => rows().find(row => row === document.activeElement || row.contains(document.activeElement));
  const move = (step: number) => {
    const all = rows();
    const current = focused();
    const next = all[Math.min(all.length - 1, Math.max(0, current ? all.indexOf(current) + step : 0))];
    next?.focus();
    next?.scrollIntoView({ block: 'nearest' });
  };
  const press = (row: HTMLElement | undefined, decision: string) => {
    row?.querySelector<HTMLButtonElement>(`.review-actions button[value="${decision}"]`)?.click();
  };

  document.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (document.activeElement?.matches('input:not([type=checkbox]), select, textarea, [contenteditable]')) return;
    const key = event.key.toLowerCase();
    const row = focused();
    if (key === 'j') move(1);
    else if (key === 'k') move(-1);
    else if (key === 'x' && row) {
      const box = row.querySelector<HTMLInputElement>('.review-select');
      if (box) { box.checked = !box.checked; refreshSelection(); }
    } else if (key === 'a') press(row, 'accept');
    else if (key === 'r') press(row, 'reject');
    else if (key === 'u') press(row, 'reopen');
    else return;
    event.preventDefault();
  });

  if (bulkForm) refreshSelection();
}
