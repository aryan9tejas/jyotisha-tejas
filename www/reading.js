'use strict';
/* Jyotisha Tejas Life reading: Rasi plus Navamsa interpretation by the 15 framework sections. Rules live in rule_library and are compiled into py/jh/reading_data.py.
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
    const pr = fx.planets.map(p => [p.planet, p.rasi + (p.rasi_dig ? ` (${p.rasi_dig})` : ''), p.navamsa + (p.navamsa_dig ? ` (${p.navamsa_dig})` : ''),
      [p.vargottama ? 'vargottama' : '', p.retro ? 'retrograde' : '', p.combust ? 'combust' : ''].filter(Boolean).join(', ') || '-']);
    return `<details class="rd-more"><summary>Chart facts behind this section</summary>`
      + tbl(['Chart', 'House', 'Sign', 'Planets', 'Lord and placement'], hr)
      + (pr.length ? tbl(['Planet', 'Rasi', 'Navamsa', 'State'], pr) : '') + '</details>';
  }
  function timingHTML(t) {
    const cur = t.current.map(c => `${c.level}: <b>${esc(c.lord)}</b> (${esc(c.start)} to ${esc(c.end)})`).join(' &middot; ');
    return `<h5 class="rd-g tm">Timing</h5><p class="rd-cur">${cur}</p>`
      + tbl(['Mahadasa', 'From', 'To', 'Emphasis', 'Rasi', 'Navamsa'], t.periods.map(p => [{html: (p.now ? '<b>' + esc(p.lord) + ' (now)</b>' : esc(p.lord))}, p.start, p.end, p.theme, p.rasi, p.navamsa]));
  }
  function secHTML(s) {
    const body = `<p class="rd-q">${esc(s.question)}</p><p class="rd-pt">${esc(s.pattern_text)}</p>`
      + group('Strengths', s.strengths, 'st') + group('Growth areas', s.growth, 'gr') + group('Mixed or conditional', s.mixed, 'mx') + group('Character notes', s.notes, 'nt')
      + (s.timing ? timingHTML(s.timing) : '') + factsHTML(s.facts);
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
      ${kv([['Rasi lagna', b.rasi_lagna], ['Navamsa lagna', b.navamsa_lagna], ['Navamsa lagna counted from Rasi lagna', ord(b.pair)], ['Moon', `${b.moon}, ${b.nakshatra}`]])}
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
      $$('.rd-go', p).forEach(a => a.onclick = ev => { ev.preventDefault(); const d = $(`.rd-sec[data-id="${a.dataset.id}"]`, p); if (d) { d.open = true; d.scrollIntoView({behavior: 'smooth', block: 'start'}); } });
    };
    paint();
  }
  return {load};
})();
