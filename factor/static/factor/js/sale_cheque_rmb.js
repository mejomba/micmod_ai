/* Read-only historical rate display for cheque rows. No payment serialization or calculations. */
(function () {
  'use strict';
  function init() {
    const root = document.getElementById('sac-root');
    const configNode = document.getElementById('sac-cheque-rmb-config');
    const rows = root && root.querySelector('#sac-rows');
    if (!rows || !configNode || root.dataset.chequeRmbBound === '1') return;
    let config;
    try { config = JSON.parse(configNode.textContent); } catch (_) { return; }
    if (!config || !config.url || !config.token || !config.labels) return;
    root.dataset.chequeRmbBound = '1';
    const cache = new Map(), pending = new Set(), failed = new Set();
    let scheduled = false, language;
    try { language = localStorage.getItem('Dason-language'); } catch (_) {}
    language = (language || document.documentElement.lang) === 'en' ? 'en' : 'fa';
    const t = key => config.labels[language][key];
    const validDay = value => /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value || '');
    const cards = () => Array.from(rows.children).filter(row => row.classList.contains('sac-row'));
    function selectedDay(card) {
      const type = card.querySelector('[data-sac="type"]');
      const receipt = card.querySelector('[data-sac="receipt"]');
      if (!type || type.value !== 'check' || !receipt) return null;
      return validDay(receipt.dataset.gdate) ? receipt.dataset.gdate : '';
    }
    function make(tag, className, value) {
      const el = document.createElement(tag);
      if (className) el.className = className;
      if (value !== undefined) el.textContent = value;
      return el;
    }
    function metric(label, value, cls) {
      const box = make('span', 'sac-cheque-rmb-metric ' + (cls || ''));
      box.append(make('span', 'sac-cheque-rmb-label', label));
      const text = make('b', 'sac-cheque-rmb-value', value);
      text.dir = 'ltr';
      box.append(text);
      return box;
    }
    function render(card, day, result) {
      let panel = card.querySelector('.sac-cheque-rmb');
      if (day === null) {
        if (panel) panel.remove();
        return;
      }
      const grid = card.querySelector('.sac-v6-grid');
      if (!grid) return;
      if (!panel) {
        panel = make('div', 'sac-cheque-rmb');
        panel.setAttribute('role', 'status');
        panel.setAttribute('aria-live', 'polite');
        grid.append(panel);
      }
      const status = !day ? 'missing_date' : (result ? result.status : 'loading');
      const signature = JSON.stringify([language, day, status, result || null]);
      if (panel.dataset.signature === signature) return;
      panel.dataset.signature = signature;
      panel.dataset.rmbStatus = status;
      panel.dir = language === 'en' ? 'ltr' : 'rtl';
      const statusKeys = {
        missing_date: 'sac_cheque_rmb_missing', loading: 'sac_cheque_rmb_loading',
        pending: 'sac_rmb_pending', unavailable: 'sac_rmb_unavailable', error: 'sac_rmb_error'
      };
      const hasRate = result && typeof result.rate === 'string' &&
        (status === 'available' || status === 'fallback');
      const rateBox = make('span', 'sac-cheque-rmb-metric sac-cheque-rmb-main');
      rateBox.append(make('span', 'sac-cheque-rmb-label', t('sac_cheque_rmb_title')));
      if (hasRate) {
        const rate = make('b', 'sac-cheque-rmb-rate', result.rate);
        rate.dir = 'ltr';
        rateBox.append(rate, make('small', 'sac-cheque-rmb-label', t('sac_rmb_unit')));
      } else {
        rateBox.append(make('b', 'sac-cheque-rmb-message', t(statusKeys[status] || 'sac_rmb_error')));
      }
      const content = [rateBox];
      if (result && result.basis) {
        content.push(metric(t('sac_cheque_rmb_basis'), result.basis[language]));
      }
      if (hasRate && result.recorded) {
        content.push(metric(t('sac_rmb_recorded_date'), result.recorded[language]));
      }
      if (status === 'fallback') {
        content.push(make('small', 'sac-cheque-rmb-note', t('sac_cheque_rmb_fallback')));
      }
      panel.replaceChildren(...content);
    }
    async function lookup(days) {
      days.forEach(day => pending.add(day));
      try {
        const url = new URL(config.url, window.location.origin);
        days.forEach(day => url.searchParams.append('receipt', day));
        const response = await fetch(url.toString(), {
          credentials: 'same-origin', cache: 'no-store',
          headers: {'Accept': 'application/json', 'X-SAC-RMB-Token': config.token}
        });
        if (!response.ok) throw new Error('HTTP ' + response.status);
        const payload = await response.json();
        if (!payload || !payload.rates) throw new Error('Invalid rate response');
        for (const day of days) {
          const value = payload.rates[day];
          if (!value || !['available','fallback','pending','unavailable','error'].includes(value.status)) {
            failed.add(day);
          } else if (value.status === 'error') {
            failed.add(day);
            // Preserve the returned basis date even for a server-side error.
            cache.set(day, value);
          } else {
            cache.set(day, value);
          }
        }
      } catch (_) {
        days.forEach(day => failed.add(day));
      } finally {
        days.forEach(day => pending.delete(day));
        schedule();
      }
    }
    function refresh() {
      scheduled = false;
      if (root.hidden) return;
      const active = new Set(), needed = new Set();
      for (const card of cards()) {
        const day = selectedDay(card);
        if (day) active.add(day);
        const result = day && (cache.get(day) || (failed.has(day) ? {status:'error'} : null));
        render(card, day, result || null);
        if (day && !cache.has(day) && !pending.has(day) && !failed.has(day)) needed.add(day);
      }
      // A failed date may be retried after the user leaves that date and selects it again.
      // No automatic failure loop or repeated requests from payment amount edits.
      for (const day of failed) {
        if (!active.has(day)) { failed.delete(day); cache.delete(day); }
      }
      const dates = Array.from(needed);
      for (let i=0; i<dates.length; i+=101) lookup(dates.slice(i, i+101));
    }
    function schedule() {
      if (scheduled) return;
      scheduled = true;
      Promise.resolve().then(refresh);
    }
    // The existing calendar updates data-gdate for selection, today and clear;
    // watch that attribute instead of touching payment calculation or save logic.
    new MutationObserver(records => {
      if (records.some(record => (record.type === 'childList' && record.target === rows) ||
          (record.type === 'attributes' && record.target.matches('[data-sac="receipt"]')))) schedule();
    }).observe(rows, {childList:true, subtree:true, attributes:true, attributeFilter:['data-gdate']});
    new MutationObserver(schedule).observe(root, {attributes:true, attributeFilter:['hidden']});
    for (const event of ['change', 'input']) {
      rows.addEventListener(event, e => {
        if (e.target.matches('[data-sac="type"],[data-sac="receipt"]')) schedule();
      });
    }
    function setLanguage(lang) {
      language = lang === 'en' ? 'en' : 'fa';
      schedule();
    }
    new MutationObserver(() => setLanguage(document.documentElement.lang)).observe(
      document.documentElement, {attributes:true, attributeFilter:['lang']});
    document.addEventListener('click', event => {
      const link = event.target.closest && event.target.closest('.language[data-lang]');
      if (link && ['fa','en'].includes(link.dataset.lang)) setLanguage(link.dataset.lang);
    });
    schedule();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
