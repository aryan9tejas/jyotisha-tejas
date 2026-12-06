'use strict';
/* Jyotisha Tejas Life reading: Rasi plus Navamsa interpretation by the 19 framework sections. Rules live in rule_library and are compiled into py/jh/reading_data.py.
   Needs app.js globals: api, esc, $, $$, guard, payload, tbl, S. */
const Rd = (() => {
  const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* ignore */ } };
  const O = {intimacy: lsGet('jt_rd_int', true), ids: lsGet('jt_rd_ids', false), open: {}};
  const BADGE = {D1: 'Rasi', D9: 'Navamsa', BOTH: 'Both', DASA: 'Timing'};
  const PCLS = {'Aligned': 'al', 'Hidden strength': 'hs', 'Early visibility, inner work needed': 'ev', 'Both tested': 'bt', 'Promise with effort': 'pe'};
  const ord = k => ({1: '1st', 2: '2nd', 3: '3rd'}[k] || k + 'th');
  const pill = p => `<span class="rd-pill ${PCLS[p] || ''}">${esc(p)}</span>`;
  const item = x => `<li><span class="rd-b ${x.chart}">${BADGE[x.chart] || x.chart}</span> ${esc(x.text)}${O.ids ? ` <code class="rd-id" title="${esc(x.tier + ' | ' + x.status + ' | ' + x.src)}">${esc(x.id)}</code>` : ''}</li>`;
  function group(title, arr, cls) {
    if (!arr.length) return '';
    const head = arr.slice(0, 5), rest = arr.slice(5);
    return `<h5 class="rd-g ${cls}">${title}</h5><ul class="rd-ul">${head.map(item).join('')}</ul>`
      + (rest.length ? `<details class="rd-more"><summary>${rest.length} more</summary><ul class="rd-ul">${rest.map(item).join('')}</ul></details>` : '');
  }
  function factsHTML(fx) {
    const hr = fx.houses.map(h => [h.chart, `${ord(h.house)} (${h.area})`, h.sign, h.planets.join(', ') || '-',
      `${h.lord} in ${h.lord_sign}, ${ord(h.lord_house)}` + (h.lord_dig ? ` (${h.lord_dig})` : '')]);
    const pr = fx.planets.map(p => [p.planet, p.rasi + (p.rasi_dig ? ` (${p.rasi_dig})` : ''), p.rasi_links, p.navamsa + (p.navamsa_dig ? ` (${p.navamsa_dig})` : ''), p.navamsa_links,
      [p.vargottama ? 'vargottama' : '', p.retro ? 'retrograde' : '', p.combust ? 'combust' : ''].filter(Boolean).join(', ') || '-']);
    return `<details class="rd-more"><summary>Chart facts behind this section</summary>`
      + tbl(['Chart', 'House', 'Sign', 'Planets', 'Lord and placement'], hr)
      + (pr.length ? tbl(['Planet', 'Rasi', 'Rasi: with and aspected by', 'Navamsa', 'Navamsa: with and aspected by', 'State'], pr) : '') + '</details>';
  }
  const TONEP = {Supportive: 'al', Mixed: 'pe', Demanding: 'bt'};
  const tpill = t => t ? `<span class="rd-pill ${TONEP[t] || ''}">${esc(t)}</span>` : '';
  const sitem = x => `<li><span class="rd-b ${x.chart}">${BADGE[x.chart] || x.chart}</span> ${esc(x.text)}${O.ids ? ` <code class="rd-id" title="${esc(x.tier + ' | ' + x.status + ' | ' + x.src)}">${esc(x.id)}</code>` : ''}</li>`;
  function sgroup(title, arr, n, cls) {
    if (!arr.length) return '';
    return `<h5 class="rd-g ${cls}">${title}${n > arr.length ? ` <span class="rd-cnt">(top ${arr.length} of ${n})</span>` : ''}</h5><ul class="rd-ul">${arr.map(sitem).join('')}</ul>`;
  }
  function periodBody(x) {
    const kvs = [['Areas activated', x.areas.join('; ')], ['Delivery route', x.route], ['Condition (Rasi)', `${x.rasi}; ${x.condition}; ${x.rasi_links}`],
      ['Navamsa', `${x.navamsa}${x.vargottama ? ', vargottama' : ''}; ${x.navamsa_links}`], ['Nature for this lagna', x.nature]];
    const s = x.surfacing, c = x.counts;
    return (x.tone_text ? `<p class="rd-pt"><b>${esc(x.tone_label || x.tone + '.')}</b> ${esc(x.tone_text)}</p>` : '') + kv(kvs)
      + `<h5 class="rd-g nt">Natal indications surfacing</h5>`
      + sgroup('Supportive', s.supportive, c.supportive, 'st') + sgroup('Testing', s.testing, c.testing, 'gr') + sgroup('Mixed or conditional', s.mixed, c.mixed, 'mx') + sgroup('Foreign and distance links', s.foreign || [], c.foreign || 0, 'fr')
      + (x.guidance ? `<p class="note"><b>Practical guidance:</b> ${esc(x.guidance)}</p>` : '');
  }
  function nowHTML(n) {
    const md = n && n.periods && n.periods[0];
    if (!md) return '';
    const ad = (md.antardasas || [])[0];
    return `<h5 class="rd-g tm">Running now: ${esc(md.lord)} mahadasa${ad ? ' / ' + esc(ad.lord) + ' antardasa ' + tpill(ad.tone) : ''}</h5>`
      + `<p class="rd-pt">Areas activated: ${esc(md.areas.join('; '))}.${ad ? ' Sub-period: ' + esc(ad.areas.join('; ')) + '.' : ''}</p>`
      + (ad ? `<p class="rd-pt">${ad.tone_label ? '<b>' + esc(ad.tone_label) + '</b> ' : ''}${esc(ad.tone_text)}</p>` : '')
      + `<p class="note">The <a href="#" class="rd-godasa">Dasa reading</a> tab shows every antardasa, the natal indications that surface in each, and the transit triggers.</p>`;
  }
  function timingHTML(t) {
    const cur = t.current.map(c => `${c.level}: <b>${esc(c.lord)}</b> (${esc(c.start)} to ${esc(c.end)})`).join(' &middot; ');
    return `<h5 class="rd-g tm">Timing</h5><p class="rd-cur">${cur}</p>`
      + tbl(['Mahadasa', 'From', 'To', 'Emphasis', 'Rasi', 'Navamsa'], t.periods.map(p => [{html: (p.now ? '<b>' + esc(p.lord) + ' (now)</b>' : esc(p.lord))}, p.start, p.end, p.theme, p.rasi, p.navamsa]))
      + nowHTML(t.now);
  }
  const bl = arr => arr.length ? `<ul class="rd-ul">${arr.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p class="note">Nothing specific stands out here.</p>';
  const lab = (arr, sym) => arr.length ? `<ul class="rd-ul rd-lab">${arr.map(x => `<li><b>${sym}</b> ${esc(x)}</li>`).join('')}</ul>` : '';
  function secHTML(s) {
    const r = s.report;
    const body = `<p class="rd-q">Central question: ${esc(s.question)}</p><p class="rd-pt">${esc(s.pattern_text)}</p><p class="rd-pr">Pattern: ${pill(s.pattern)}</p>`
      + `<h5 class="rd-g rs">Rasi: the outer blueprint</h5>${bl(r.rasi)}`
      + `<h5 class="rd-g nv">Navamsa: the inner reality</h5>${bl(r.navamsa)}`
      + `<h5 class="rd-g cb">Combined</h5><p>${esc(r.combined)}</p>`
      + (r.strengths.length ? `<h5 class="rd-g st">Strengths</h5>${lab(r.strengths, '+')}` : '')
      + (r.watch.length ? `<h5 class="rd-g gr">Watch-outs and growth areas</h5>${lab(r.watch, '-')}` : '')
      + (r.mixed.length ? `<h5 class="rd-g mx">Mixed or conditional</h5>${lab(r.mixed, '~')}` : '')
      + (s.timing ? timingHTML(s.timing) : '')
      + `<details class="rd-more"><summary>All rules behind this section (for refining)</summary>`
      + group('Strengths', s.strengths, 'st') + group('Growth areas', s.growth, 'gr') + group('Mixed or conditional', s.mixed, 'mx') + group('Character notes', s.notes, 'nt') + `</details>`
      + factsHTML(s.facts);
    return `<details class="rd-sec" data-id="${s.id}"${O.open[s.id] ? ' open' : ''}><summary><span class="rd-n">${s.id}</span> ${esc(s.title)} ${pill(s.pattern)}</summary><div class="rd-body">${body}</div></details>`;
  }
  function html(r) {
    const b = r.basics;
    const secs = r.sections.filter(s => O.intimacy || s.id !== 2);
    const gl = tbl(['#', 'Section', 'Pattern'], secs.map(s => [s.id, {html: `<a href="#" class="rd-go" data-id="${s.id}">${esc(s.title)}</a>`}, {html: pill(s.pattern)}]), {num: [0]});
    return `<p class="note">Indicative tendencies from the Rasi (D1) and Navamsa (D9) charts. They describe patterns and potential, not fixed outcomes, and are most useful as prompts for reflection.</p>
      <div class="row rd-ctl"><label class="chk"><input type="checkbox" id="rdInt"${O.intimacy ? ' checked' : ''}> Include section 2 (intimacy)</label>
        <label class="chk"><input type="checkbox" id="rdIds"${O.ids ? ' checked' : ''}> Show rule IDs (for refining)</label>
        <button id="rdAll" class="sec" type="button">Expand all</button><button id="rdNone" class="sec" type="button">Collapse all</button></div>
      ${kv([['Rasi lagna', b.rasi_lagna + (b.lagna_nakshatra ? ', ' + b.lagna_nakshatra : '')], ['Navamsa lagna', b.navamsa_lagna], ['Navamsa lagna counted from Rasi lagna', ord(b.pair)], ['Moon', `${b.moon}, ${b.nakshatra}`], ['Gana and yoni (Moon star)', [b.gana, b.yoni].filter(Boolean).join(', ') || '-']])}
      <h3>At a glance</h3>${gl}
      <h3>Sections</h3><div id="rdSecs">${secs.map(secHTML).join('')}</div>
      <p class="note">Readings come from classical placement rules and your own notes, tuned over time. ${r.matched} of ${r.rules} rules applied to this chart. Use your own discretion, and treat health, legal and financial matters with a qualified professional.</p>`;
  }
  async function load(p) {
    if (!S.chart) { p.innerHTML = '<p>Calculate first.</p>'; return; }
    p.innerHTML = '<p class="note">Reading the chart...</p>';
    let r;
    try { r = await api('/api/reading', payload()); } catch (e) { p.innerHTML = `<p class="bad">${esc(e.message)}</p>`; return; }
    const paint = () => {
      $$('.rd-sec', p).forEach(d => { O.open[d.dataset.id] = d.open; });
      p.innerHTML = html(r);
      $('#rdInt', p).onchange = e => { O.intimacy = e.target.checked; lsSet('jt_rd_int', O.intimacy); paint(); };
      $('#rdIds', p).onchange = e => { O.ids = e.target.checked; lsSet('jt_rd_ids', O.ids); paint(); };
      $('#rdAll', p).onclick = () => $$('.rd-sec', p).forEach(d => { d.open = true; });
      $('#rdNone', p).onclick = () => $$('.rd-sec', p).forEach(d => { d.open = false; });
      $$('.rd-godasa', p).forEach(a => a.onclick = ev => { ev.preventDefault(); const b = document.querySelector('#tabs button[data-t="dasareading"]'); if (b) b.click(); });
      $$('.rd-go', p).forEach(a => a.onclick = ev => { ev.preventDefault(); const d = $(`.rd-sec[data-id="${a.dataset.id}"]`, p); if (d) { d.open = true; d.scrollIntoView({behavior: 'smooth', block: 'start'}); } });
    };
    paint();
  }
  function dasaHTML(r) {
    const md = r.periods;
    const adRow = a => `<details class="rd-sec rd-ad"${a.now ? ' open' : ''}><summary>${esc(a.lord)} antardasa <span class="rd-dt">${esc(a.start)} to ${esc(a.end)}</span> ${tpill(a.tone)}${a.now ? ' <span class="rd-pill hs">now</span>' : a.past ? ' <span class="rd-dt">past</span>' : ''}</summary><div class="rd-body">${periodBody(a)}</div></details>`;
    const mdBlock = (m, i) => `<details class="rd-sec"${i === 0 ? ' open' : ''}><summary><span class="rd-n">${esc(m.lord.slice(0, 2))}</span> ${esc(m.lord)} mahadasa <span class="rd-dt">${esc(m.start)} to ${esc(m.end)}</span>${m.now ? ' <span class="rd-pill hs">now</span>' : ' <span class="rd-dt">next</span>'}</summary>
      <div class="rd-body"><p class="rd-q">${esc(m.theme)}</p>${periodBody(m)}<h4>Antardasas in the ${esc(m.lord)} mahadasa</h4>${m.antardasas.map(adRow).join('')}</div></details>`;
    return `<p class="note">How the horoscope's promises surface in each period. Each period shows the houses it activates, the route it delivers through (nakshatra and star lord), the condition of the planet in Rasi and Navamsa, and the natal indications that involve it. Tone describes how the sub-period lord sits with the main period lord. These are tendencies to work with, not fixed outcomes.</p>
      ${kv([['Lagna', r.lagna], ['Moon', `${r.moon}, ${r.nakshatra}`], ['As of', r.when]])}
      ${r.transit && r.transit.length ? `<h3>Transit triggers now</h3><ul class="rd-ul">${r.transit.map(t => `<li>${esc(t)}</li>`).join('')}</ul>` : ''}
      <h3>Current and next mahadasa</h3>${md.map(mdBlock).join('')}`;
  }
  async function loadDasa(p) {
    if (!S.chart) { p.innerHTML = '<p>Calculate first.</p>'; return; }
    p.innerHTML = '<p class="note">Reading the periods...</p>';
    let r;
    try { r = await api('/api/dasa_reading', payload()); } catch (e) { p.innerHTML = `<p class="bad">${esc(e.message)}</p>`; return; }
    p.innerHTML = `<div class="row rd-ctl"><label class="chk"><input type="checkbox" id="rdIds2"${O.ids ? ' checked' : ''}> Show rule IDs (for refining)</label></div><div id="rdDasa">${dasaHTML(r)}</div>`;
    $('#rdIds2', p).onchange = e => { O.ids = e.target.checked; lsSet('jt_rd_ids', O.ids); $('#rdDasa', p).innerHTML = dasaHTML(r); };
  }
  return {load, loadDasa};
})();
