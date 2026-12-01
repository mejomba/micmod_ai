(() => {
    'use strict';
    const host = document.getElementById('history-chart');
    const data = document.getElementById('history-data');
    const info = document.getElementById('history-hover');
    if (!host || !data) return;
    const rows = JSON.parse(data.textContent);
    const number = value => value === null ? null : Number(value);
    const series = [
        {key: 'portal', color: '#3699ff', label: host.dataset.portal},
        {key: 'market', color: '#0a996e', label: 'TGJU'}
    ];
    const values = rows.flatMap(row => series.map(s => number(row[s.key]))).filter(v => v !== null && Number.isFinite(v));
    if (!values.length) {
        host.textContent = host.dataset.empty;
        return;
    }
    const ns = 'http://www.w3.org/2000/svg';
    const width = 1100, height = 340, left = 96, right = 28, top = 20, bottom = 45;
    const min = Math.min(...values), max = Math.max(...values);
    const padding = Math.max((max - min) * .08, max * .005, 1);
    const lo = Math.max(0, min - padding), hi = max + padding;
    const x = i => left + (rows.length === 1 ? .5 : i / (rows.length - 1)) * (width - left - right);
    const y = v => top + (hi - v) / (hi - lo) * (height - top - bottom);
    const fmt = v => v === null ? '—' : new Intl.NumberFormat(undefined, {maximumFractionDigits: 4}).format(v);
    function element(tag, attrs, parent) {
        const node = document.createElementNS(ns, tag);
        Object.entries(attrs).forEach(([key, val]) => node.setAttribute(key, val));
        parent.appendChild(node);
        return node;
    }
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', host.dataset.portal + ' / TGJU — IRR');
    svg.style.direction = 'ltr';
    svg.style.minHeight = '300px';
    host.appendChild(svg);
    for (let i = 0; i <= 5; i++) {
        const v = lo + (hi - lo) * i / 5;
        element('line', {x1: left, x2: width - right, y1: y(v), y2: y(v), stroke: 'currentColor', opacity: .13}, svg);
        element('text', {x: left - 8, y: y(v) + 4, 'text-anchor': 'end', fill: 'currentColor', 'font-size': 12}, svg).textContent = fmt(Math.round(v));
    }
    const tickCount = Math.min(7, rows.length);
    for (let i = 0; i < tickCount; i++) {
        const index = tickCount === 1 ? 0 : Math.round(i * (rows.length - 1) / (tickCount - 1));
        element('text', {x: x(index), y: height - 13, 'text-anchor': 'middle', fill: 'currentColor', 'font-size': 12}, svg).textContent = rows[index].jalali;
    }
    series.forEach(s => {
        let path = '', started = false;
        rows.forEach((row, i) => {
            const v = number(row[s.key]);
            if (v === null) { started = false; return; }
            path += (started ? ' L ' : ' M ') + x(i) + ' ' + y(v);
            started = true;
        });
        element('path', {d: path, fill: 'none', stroke: s.color, 'stroke-width': 2.4, 'stroke-linejoin': 'round'}, svg);
        rows.forEach((row, i) => {
            const v = number(row[s.key]);
            if (v === null) return;
            const dot = element('circle', {cx: x(i), cy: y(v), r: rows.length > 200 ? 1.5 : 3, fill: s.color}, svg);
            element('title', {}, dot).textContent = row.jalali + ' — ' + s.label + ': ' + fmt(v);
        });
    });
    const cursor = element('line', {x1: left, x2: left, y1: top, y2: height-bottom, stroke: 'currentColor', opacity: 0, 'stroke-dasharray': '4 4'}, svg);
    svg.addEventListener('pointermove', event => {
        const rect = svg.getBoundingClientRect();
        // Account for viewBox letterboxing on narrow screens.
        const point = svg.createSVGPoint();
        point.x = event.clientX; point.y = event.clientY;
        const pos = point.matrixTransform(svg.getScreenCTM().inverse());
        const i = Math.max(0, Math.min(rows.length - 1, Math.round((pos.x-left)/(width-left-right)*(rows.length-1))));
        const row = rows[i];
        cursor.setAttribute('x1', x(i)); cursor.setAttribute('x2', x(i)); cursor.setAttribute('opacity', '.5');
        info.textContent = row.jalali + ' | ' + host.dataset.portal + ': ' + fmt(number(row.portal)) +
            (row.carried ? ' (' + host.dataset.carried + ')' : '') + ' | TGJU: ' + fmt(number(row.market)) + ' | Δ: ' + fmt(number(row.percent)) + '%';
    });
    svg.addEventListener('pointerleave', () => { cursor.setAttribute('opacity', '0'); });
})();
