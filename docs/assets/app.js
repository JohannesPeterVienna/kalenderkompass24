/* Kalenderkompass 24 — alle Werkzeuge laufen im Browser, Eingaben verlassen das Gerät nicht. */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const MONTHS = ["Jänner","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"];
  const MONTHS_DE = ["Januar",...MONTHS.slice(1)];
  const MSHORT = ["Jän","Feb","Mär","Apr","Mai","Jun","Jul","Aug","Sep","Okt","Nov","Dez"];
  const MSHORT_DE = ["Jan",...MSHORT.slice(1)];
  const WD = ["So","Mo","Di","Mi","Do","Fr","Sa"];
  const WDL = ["Sonntag","Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag"];
  const store = {
    get(k){ try { return localStorage.getItem(k); } catch { return null; } },
    set(k,v){ try { localStorage.setItem(k,v); } catch {} }
  };
  const iso = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
  const parse = s => { const [y,m,d] = s.split("-").map(Number); return new Date(y, m-1, d); };
  const add = (d, n) => { const x = new Date(d); x.setDate(x.getDate()+n); return x; };
  const today = () => { const t = new Date(); return new Date(t.getFullYear(), t.getMonth(), t.getDate()); };
  const days = (a, b) => Math.round((b - a) / 864e5);

  let DATA = null;
  // Österreich: Fenstertag, Deutschland: Brückentag
  const BT = (country, plural = true) => (country === "at" ? "Fenstertag" : "Brückentag") + (plural ? "e" : "");
  // Eigene Einträge aus „Mein Kalender“ (nur im Browser gespeichert): Datum → Farbe
  const ISO_RE = /^\d{4}-\d{2}-\d{2}$/;
  function ownColors(){
    try {
      const m = JSON.parse(store.get("kk24-mein") || "null"); if (!m || !Array.isArray(m.entries)) return {};
      const col = Object.fromEntries((m.cats || []).map(c => [c.id, c.color])), out = {};
      for (const e of m.entries){
        if (!ISO_RE.test(e.from || "")) continue;
        const to = ISO_RE.test(e.to || "") && e.to >= e.from ? e.to : e.from;
        for (let d = parse(e.from), n = 0; iso(d) <= to && n < 400; d = add(d,1), n++) if (!out[iso(d)]) out[iso(d)] = col[e.cat] || "#2F5D8A";
      }
      return out;
    } catch { return {}; }
  }
  const state = { country: "at", region: "wien", year: new Date().getFullYear() };

  function months(country){ return country === "at" ? MONTHS : MONTHS_DE; }
  function fmt(d, country, opts = {}){
    const m = months(country)[d.getMonth()];
    return `${opts.weekday === false ? "" : WDL[d.getDay()] + ", "}${d.getDate()}. ${m}${opts.year === false ? "" : " " + d.getFullYear()}`;
  }

  function holidays(country, region, year){
    return (DATA.h[`${country}:${region || ""}:${year}`] || []).map(([date,name,kind,note]) => ({ date: parse(date), iso: date, name, kind, note }));
  }
  function offSet(country, region, years){
    const s = new Set();
    for (const y of years) for (const h of holidays(country, region, y)) if (h.kind === "legal") s.add(h.iso);
    return s;
  }
  const isWork = (d, off) => d.getDay() !== 0 && d.getDay() !== 6 && !off.has(iso(d));

  function bridges(country, region, year){
    const off = offSet(country, region, [year-1, year, year+1]);
    const names = {};
    for (const y of [year-1, year, year+1]) for (const h of holidays(country, region, y)) if (h.kind === "legal") names[h.iso] = h.name;
    const out = [];
    let d = new Date(year, 0, 1); const end = new Date(year, 11, 31);
    while (d <= end){
      if (isWork(d, off) && !isWork(add(d,-1), off)){
        const run = []; let x = new Date(d);
        while (isWork(x, off)){ run.push(new Date(x)); x = add(x,1); }
        const before = add(d,-1), after = x;
        if (run.length <= 2 && (off.has(iso(before)) || off.has(iso(after)))){
          let s = before; while (!isWork(add(s,-1), off)) s = add(s,-1);
          let t = after; while (!isWork(add(t,1), off)) t = add(t,1);
          out.push({ days: run, start: s, end: t, free: days(s,t)+1, vacation: run.length, holiday: names[iso(before)] || names[iso(after)] });
        }
        d = x;
      } else d = add(d,1);
    }
    return out;
  }

  /* Urlaubsplaner: wählt Blöcke mit dem besten Verhältnis freie Tage / Urlaubstage */
  function plan(country, region, year, budget, from){
    const off = offSet(country, region, [year-1, year, year+1]);
    const start = from && from.getFullYear() === year ? from : new Date(year,0,1);
    const end = new Date(year, 11, 31);
    const N = days(start, end) + 1;
    const work = [], hol = [];
    for (let i=0;i<N;i++){ const d = add(start,i); work.push(isWork(d, off) ? 1 : 0); hol.push(off.has(iso(d)) && d.getDay()!==0 && d.getDay()!==6 ? 1 : 0); }
    const holPrefix = [0]; for (let i=0;i<N;i++) holPrefix.push(holPrefix[i] + hol[i]);
    const cand = [];
    for (let i=0;i<N;i++){
      if (!work[i]) continue;
      const startsFree = i===0 || !work[i-1];
      let used = 0;
      for (let j=i;j<N && used<=Math.min(budget,10);j++){
        if (work[j]) used++;
        if (used>Math.min(budget,10)) break;
        // Block muss an mindestens einer Seite an freie Tage grenzen
        if (!startsFree && j+1<N && work[j+1]) continue;
        let s=i; while (s>0 && !work[s-1]) s--;
        let t=j; while (t+1<N && !work[t+1]) t++;
        const free = t - s + 1;
        // Nur Blöcke mit einem Feiertag an einem Werktag – ein einzelner Freitag ist kein Plan
        const hasHoliday = holPrefix[t+1] - holPrefix[s] > 0;
        if (used>0 && hasHoliday) cand.push({ s, t, i, j, used, free, ratio: free/used });
      }
    }
    // Optimale Auswahl: überschneidungsfreie Blöcke, Summe Urlaubstage ≤ Budget, maximal viele freie Tage
    cand.sort((a,b) => a.t - b.t);
    const K = cand.length, B = budget;
    const prev = cand.map(c => { let lo = 0, hi = K - 1, r = -1; while (lo <= hi){ const m = (lo+hi)>>1; if (cand[m].t < c.s){ r = m; lo = m+1; } else hi = m-1; } return r; });
    const score = c => c.free * 100 - c.used; // bei Gleichstand weniger Urlaub
    const dp = Array.from({length: K+1}, () => new Float64Array(B+1));
    for (let k=1;k<=K;k++){
      const c = cand[k-1], pk = prev[k-1] + 1;
      for (let bb=0;bb<=B;bb++){
        let v = dp[k-1][bb];
        if (c.used <= bb){ const w = dp[pk][bb - c.used] + score(c); if (w > v) v = w; }
        dp[k][bb] = v;
      }
    }
    const chosen = []; let k = K, bb = B;
    while (k > 0){
      const c = cand[k-1];
      if (dp[k][bb] === dp[k-1][bb]) { k--; continue; }
      chosen.push(c); bb -= c.used; k = prev[k-1] + 1;
    }
    chosen.sort((a,b)=>a.s-b.s);
    return chosen.map(c => ({ start: add(start,c.s), end: add(start,c.t), takeFrom: add(start,c.i), takeTo: add(start,c.j), used: c.used, free: c.free }));
  }

  /* ---------- Darstellung ---------- */
  function band(el, country, region, year, extra = {}){
    const off = offSet(country, region, [year-1,year,year+1]);
    const hol = Object.fromEntries(holidays(country, region, year).map(h => [h.iso, h]));
    const br = new Set(); bridges(country, region, year).forEach(b => b.days.forEach(d => br.add(iso(d))));
    const va = extra.vacation || new Set();
    const own = extra.vacation ? {} : ownColors();
    const t = iso(today());
    const ms = country === "at" ? MSHORT : MSHORT_DE;
    let html = "";
    for (let m=0;m<12;m++){
      html += `<span class="m">${ms[m]}</span>`;
      const len = new Date(year, m+1, 0).getDate();
      for (let d=1; d<=31; d++){
        if (d>len){ html += `<span class="d x"></span>`; continue; }
        const date = new Date(year, m, d), k = iso(date), h = hol[k];
        let c = "d"; let title = `${WD[date.getDay()]} ${d}. ${ms[m]}`;
        if (date.getDay()===0 || date.getDay()===6) c += " we";
        if (h && h.kind === "legal"){ c += " ho"; title += ` – ${h.name}`; }
        else if (h){ c += " pa"; title += ` – ${h.name}`; }
        if (va.has(k)){ c += " va"; title += " – Urlaubstag"; }
        else if (br.has(k)){ c += " br"; title += ` – ${BT(country,false)}`; }
        if (k === t) c += " to";
        const oc = /^#[0-9a-fA-F]{6}$/.test(own[k] || "") ? own[k] : "";
        if (oc){ c += " own"; title += " – eigener Eintrag"; }
        html += `<span class="${c}" title="${title}"${oc ? ` style="--own:${oc}"` : ""}></span>`;
      }
    }
    el.innerHTML = html;
    el.setAttribute("aria-label", `Jahresübersicht ${year}: Feiertage rot, ${BT(country)} schwarz umrandet, eigene Einträge farbig`);
  }

  function regionLabel(country, region){
    const c = DATA.countries[country];
    return region ? c.regions[region] : c.label;
  }
  // Präposition/Artikel je Land aus dem Datenmodell: „im Saarland“, „in der Steiermark“, „in Wien“
  function regionIn(country, region){
    const art = region && DATA.art && DATA.art[region];
    return `${art ? art[1] : "in"} ${regionLabel(country, region)}`;
  }
  function regionAcc(country, region){
    const art = region && DATA.art && DATA.art[region];
    return `${art ? art[0] + " " : ""}${regionLabel(country, region)}`;
  }

  function renderNext(){
    const el = $("[data-next]"); if (!el) return;
    const t = today();
    const list = [...holidays(state.country, state.region, t.getFullYear()), ...holidays(state.country, state.region, t.getFullYear()+1)]
      .filter(h => h.kind === "legal" && h.date >= t);
    const h = list[0]; if (!h) return;
    const n = days(t, h.date);
    const rel = n === 0 ? "<em>Heute.</em>" : n === 1 ? "<em>Morgen.</em>" : `In <em>${n}</em> Tagen.`;
    const sheet = el.classList.contains("plain")
      ? `<div class="sheet" aria-hidden="true"><div class="sm-h">${months(state.country)[h.date.getMonth()]}</div><div class="sm-d">${h.date.getDate()}</div><div class="sm-w">${WD[h.date.getDay()]} · KW ${isoWeek(h.date).week}</div></div>` : "";
    el.innerHTML = `<div class="sheet-wrap"><div><div class="rel">Nächster freier Tag · ${regionLabel(state.country, state.region)}</div><div class="when">${rel}</div><div class="what">${h.name}</div><div class="rel">${fmt(h.date, state.country)}</div></div>${sheet}</div>`;
  }

  function renderBridges(){
    $$("[data-bridges]").forEach(el => {
      const list = bridges(state.country, state.region, state.year);
      if (!list.length){ el.innerHTML = `<li class="empty">Für ${regionAcc(state.country,state.region)} gibt es ${state.year} keine ${BT(state.country)} mit ein oder zwei Urlaubstagen.</li>`; return; }
      el.innerHTML = list.map(b => {
        const take = b.days.map(d => `${WD[d.getDay()]} ${d.getDate()}. ${(state.country==="at"?MSHORT:MSHORT_DE)[d.getMonth()]}`).join(" + ");
        const d0 = b.days[0], dt = `${String(d0.getDate()).padStart(2,"0")}.${String(d0.getMonth()+1).padStart(2,"0")}.`;
        return `<li class="bridge"><span class="dt">${dt}</span><div><div class="take">${take}</div><div class="muted small">rund um ${b.holiday} · frei von ${fmt(b.start,state.country,{year:false})} bis ${fmt(b.end,state.country,{year:false})}</div></div><div class="ratio"><b${b.free / b.vacation >= 4 ? ' class="best"' : ""}>${b.vacation} → ${b.free}</b><span class="muted">Tage</span></div></li>`;
      }).join("");
    });
  }

  function renderTable(){
    $$("[data-table]").forEach(el => {
      const rows = holidays(state.country, state.region, state.year);
      el.innerHTML = rows.map(h => {
        const we = h.date.getDay()===0 || h.date.getDay()===6;
        return `<tr class="${we?"we":""} ${h.kind==="patron"?"patron":""}"><td class="date">${h.date.getDate()}. ${months(state.country)[h.date.getMonth()]}</td><td>${WDL[h.date.getDay()]}</td><td>${h.name}${h.note?`<div class="small muted">${h.note}</div>`:""}</td></tr>`;
      }).join("");
    });
    $$("[data-year-label]").forEach(e => e.textContent = state.year);
    $$("[data-region-label]").forEach(e => e.textContent = regionLabel(state.country, state.region));
    $$("[data-region-in]").forEach(e => e.textContent = regionIn(state.country, state.region));
    $$("[data-bt]").forEach(e => e.textContent = BT(state.country));
    $$("[data-bt-sg]").forEach(e => e.textContent = BT(state.country, false));
  }

  function renderBands(){
    $$("[data-band]").forEach(el => band(el, state.country, state.region, state.year));
    $$("[data-band-title]").forEach(el => el.textContent = el.textContent.replace(/\b20\d\d\b/, state.year));
  }

  function renderPlanner(){
    const root = $("[data-planner]"); if (!root) return;
    const budget = +$("[data-budget]", root).value;
    $("[data-budget-out]", root).textContent = budget;
    const t = today();
    const from = state.year === t.getFullYear() ? t : null;
    const res = plan(state.country, state.region, state.year, budget, from);
    const used = res.reduce((a,b)=>a+b.used,0), free = res.reduce((a,b)=>a+b.free,0);
    const va = new Set(); const off = offSet(state.country,state.region,[state.year]);
    res.forEach(r => { for (let d=new Date(r.takeFrom); d<=r.takeTo; d=add(d,1)) if (isWork(d, off)) va.add(iso(d)); });
    $("[data-plan-sum]", root).innerHTML = res.length
      ? `Mit <b>${used}</b> Urlaubstagen kommst du auf <b>${free}</b> freie Tage in ${res.length} ${res.length===1?"Block":"Blöcken"}${from?" (ab heute gerechnet)":""}.`
      : "Für diesen Zeitraum findet der Planer keinen Block rund um Feiertage mehr.";
    if (res.length && used < budget) $("[data-plan-sum]", root).innerHTML += ` <span class="muted">Die übrigen ${budget-used} Tage bringen rund um Feiertage keinen Vorteil mehr – leg sie in einen längeren Urlaub, etwa im Sommer.</span>`;
    $("[data-plan-list]", root).innerHTML = res.map(r => `<li class="bridge"><span class="chip">${r.used}</span><div><div class="take">${fmt(r.start,state.country,{year:false})} – ${fmt(r.end,state.country,{year:false})}</div><div class="muted small">Urlaub nehmen: ${fmt(r.takeFrom,state.country,{weekday:false,year:false})}${r.used>1?` bis ${fmt(r.takeTo,state.country,{weekday:false,year:false})}`:""}</div></div><div class="ratio"><b>${r.free}</b><span class="small muted">Tage frei</span></div></li>`).join("");
    const b = $("[data-plan-band]", root); if (b) band(b, state.country, state.region, state.year, { vacation: va });
  }

  function ics(){
    const rows = holidays(state.country, state.region, state.year);
    const stamp = new Date().toISOString().replace(/[-:]/g,"").replace(/\.\d+/,"");
    const lines = ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Kalenderkompass 24//DE","CALSCALE:GREGORIAN",`X-WR-CALNAME:Feiertage ${state.year} ${regionLabel(state.country,state.region)}`];
    rows.forEach((h,i) => {
      const d = h.iso.replace(/-/g,""), e = iso(add(h.date,1)).replace(/-/g,"");
      lines.push("BEGIN:VEVENT",`UID:${d}-${i}-${state.country}-${state.region}@kalenderkompass24.de`,`DTSTAMP:${stamp}`,`DTSTART;VALUE=DATE:${d}`,`DTEND;VALUE=DATE:${e}`,`SUMMARY:${h.name}`,"TRANSP:TRANSPARENT","END:VEVENT");
    });
    lines.push("END:VCALENDAR");
    const blob = new Blob([lines.join("\r\n")], { type: "text/calendar" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `feiertage-${state.year}-${state.region || state.country}.ics`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  /* ISO-Kalenderwoche */
  function isoWeek(d){
    const x = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    const day = x.getUTCDay() || 7; x.setUTCDate(x.getUTCDate() + 4 - day);
    const y0 = new Date(Date.UTC(x.getUTCFullYear(),0,1));
    return { week: Math.ceil(((x - y0) / 864e5 + 1) / 7), year: x.getUTCFullYear() };
  }
  function renderKW(){
    $$("[data-kw-now]").forEach(el => {
      const t = today(), w = isoWeek(t);
      const mon = add(t, -((t.getDay()+6)%7)), sun = add(mon, 6);
      el.innerHTML = `<b>KW ${w.week}</b><span>${fmt(mon,"at",{year:false})} bis ${fmt(sun,"at")}</span>`;
    });
    $$("[data-kw-row]").forEach(tr => { if (tr.dataset.kwRow === `${isoWeek(today()).year}-${isoWeek(today()).week}`) tr.style.background = "var(--sea-soft)"; });
  }

  /* Arbeitstage-Rechner */
  function renderWorkdays(){
    const root = $("[data-workdays]"); if (!root) return;
    const a = $("[name=from]", root).value, b = $("[name=to]", root).value, out = $("[data-workdays-out]", root);
    if (!a || !b){ out.textContent = "Wähle Start- und Enddatum."; return; }
    let s = parse(a), e = parse(b);
    if (e < s) [s,e] = [e,s];
    if (!ISO_RE.test(a) || !ISO_RE.test(b) || iso(parse(a)) !== a || iso(parse(b)) !== b) {
      out.textContent = "Bitte gib zwei gültige Kalenderdaten ein."; return;
    }
    const years = [];
    for (let y = s.getFullYear(); y <= e.getFullYear(); y++) {
      if (!Object.prototype.hasOwnProperty.call(DATA.h, `${state.country}:${state.region || ""}:${y}`)) {
        out.textContent = "Für diesen Zeitraum liegen keine vollständigen Feiertagsdaten vor. Bitte wähle Daten zwischen 2025 und 2030."; return;
      }
      years.push(y);
    }
    const off = offSet(state.country, state.region, years);
    let total = 0, work = 0, hol = 0, we = 0;
    for (let d = new Date(s); d <= e; d = add(d,1)){
      total++;
      if (d.getDay()===0 || d.getDay()===6) we++;
      else if (off.has(iso(d))) hol++;
      else work++;
    }
    out.innerHTML = `<p class="plan-sum"><b>${work}</b> Arbeitstage zwischen ${fmt(s,state.country)} und ${fmt(e,state.country)} (beide Tage mitgezählt).</p><table class="tbl"><tbody><tr><td>Kalendertage gesamt</td><td>${total}</td></tr><tr><td>Samstage und Sonntage</td><td>${we}</td></tr><tr><td>Feiertage an Werktagen (${regionLabel(state.country,state.region)})</td><td>${hol}</td></tr><tr><td>Differenz ohne Starttag</td><td>${total-1} Tage</td></tr></tbody></table>`;
  }

  /* ---------- Teilbarer Link und Ergebnis kopieren (Urlaubsplaner, Arbeitstage-Rechner) ---------- */
  // Werte aus der Adresse übernehmen – nur geprüfte Werte, nichts davon wird als HTML eingesetzt
  function applyShareParams(){
    const q = new URLSearchParams(location.search);
    if (!["land","region","jahr","tage","von","bis"].some(k => q.has(k))) return;
    state.region = "";   // Link ohne Region = ohne Bundesland, nicht das hier gemerkte
    const c = q.get("land"); if (c === "at" || c === "de") state.country = c;
    const r = q.get("region"); if (r && Object.prototype.hasOwnProperty.call(DATA.countries[state.country].regions, r)) state.region = r;
    const y = Number(q.get("jahr")); if (q.has("jahr") && $$("select[data-year] option").some(o => +o.value === y)) state.year = y;
    const w = $("[data-workdays]");
    if (w) for (const [k, n] of [["von","from"],["bis","to"]]){ const v = q.get(k) || ""; if (ISO_RE.test(v) && iso(parse(v)) === v) $(`[name=${n}]`, w).value = v; }
    const b = $("[data-budget]"), t = Number(q.get("tage"));
    if (b && q.has("tage") && Number.isInteger(t) && t >= +b.min && t <= +b.max) b.value = t;
  }
  function shareLink(){
    const p = new URLSearchParams({ land: state.country, region: state.region || "" });   // region immer, auch leer
    const w = $("[data-workdays]"), b = $("[data-planner] [data-budget]");
    if (w){ p.set("von", $("[name=from]", w).value); p.set("bis", $("[name=to]", w).value); }
    if (b){ p.set("jahr", state.year); p.set("tage", b.value); }
    return location.origin + location.pathname + "?" + p.toString();
  }
  function resultText(){
    const w = $("[data-workdays-out]"), pl = $("[data-planner]");
    const line = el => el.innerText.split("\n").map(x => x.trim()).filter(Boolean).join(" · ");
    let t = "";
    if (w) t = [line($(".plan-sum", w) || w), ...$$("tr", w).map(tr => $$("td", tr).map(td => td.innerText.trim()).join(": "))].join("\n");
    else if (pl) t = [`Urlaubsplaner ${state.year}, ${regionLabel(state.country, state.region)}: ` + line($("[data-plan-sum]", pl)), ...$$("[data-plan-list] li", pl).map(li => "– " + line(li))].join("\n");
    return t + "\n" + shareLink();
  }
  function copyTo(text, msgEl, ok){
    const say = s => { if (msgEl) msgEl.textContent = s; };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(() => say(ok), () => say("Kopieren nicht möglich – bitte markieren: " + text));
    else say("Kopieren nicht möglich – bitte markieren: " + text);
  }

  /* ---------- Steuerung ---------- */
  function fillRegions(){
    $$("[data-region]").forEach(sel => {
      const c = DATA.countries[state.country];
      sel.innerHTML = (state.country === "de" ? `<option value="">bundesweit</option>` : `<option value="">ganz Österreich</option>`) +
        Object.entries(c.regions).map(([k,v]) => `<option value="${k}">${v}</option>`).join("");
      sel.value = state.region;
    });
    $$("[data-country]").forEach(sel => sel.value = state.country);
    $$("[data-year]").forEach(sel => sel.value = state.year);
  }
  /* Kalender zum Ausdrucken: Monatsraster und Feiertagsliste für Land, Bundesland und Jahr */
  function renderPrint(){
    const el = $("[data-print-cal]"); if (!el) return;
    const rows = holidays(state.country, state.region, state.year);
    const hol = Object.fromEntries(rows.map(h => [h.iso, h]));
    const ms = months(state.country), wd = ["Mo","Di","Mi","Do","Fr","Sa","So"];
    let html = "";
    for (let m = 0; m < 12; m++){
      const first = new Date(state.year, m, 1), cells = Array((first.getDay() + 6) % 7).fill("<td></td>");
      for (let d = new Date(first); d.getMonth() === m; d = add(d, 1)){
        const h = hol[iso(d)];
        const attr = h && h.kind === "legal" ? ` style="color:var(--red);font-weight:700"` : (d.getDay() === 0 || d.getDay() === 6) ? ` class="muted"` : "";
        cells.push(`<td${attr}${h ? ` title="${h.name}"` : ""}>${d.getDate()}</td>`);
      }
      let body = ""; for (let i = 0; i < cells.length; i += 7) body += "<tr>" + cells.slice(i, i + 7).join("") + "</tr>";
      html += `<div><h3 style="margin:0 0 6px;font-size:1rem">${ms[m]}</h3><table class="mini"><thead><tr>${wd.map(x => `<th>${x}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table></div>`;
    }
    el.innerHTML = html;
    const list = $("[data-print-list]");
    if (list) list.innerHTML = rows.map(h => `<li>${h.date.getDate()}. ${ms[h.date.getMonth()]}: ${h.name}</li>`).join("");
  }
  // Jahreswahl per Schaltfläche (Länderseiten, Druckkalender)
  function syncYears(){ $$("[data-set-year]").forEach(b => b.setAttribute("aria-pressed", String(+b.dataset.setYear === state.year))); }
  // Sprungmarken: #jahr-2028 wählt das Jahr, auf Länderseiten wählt #wien das Bundesland
  function applyHash(){
    let h = ''; try { h = decodeURIComponent(location.hash.slice(1)); } catch (e) { return false; }
    const y = /^jahr-(\d{4})$/.exec(h);
    if (y){ if ($(`[data-set-year="${y[1]}"]`)) state.year = +y[1]; return false; }
    if (h && document.body.dataset.fixed && $("[data-region]") && Object.prototype.hasOwnProperty.call(DATA.countries[state.country].regions, h)){ state.region = h; return true; }
    return false;
  }
  function renderAll(){ renderNext(); renderBands(); renderBridges(); renderTable(); renderPlanner(); renderWorkdays(); renderPrint(); syncYears(); navLabel();
    document.dispatchEvent(new CustomEvent("kk:change", { detail: { ...state } })); }
  // Menüpunkt passt sich dem Land an: Fenstertage (AT) / Brückentage (DE)
  function navLabel(){
    const c = DATA ? state.country : (store.get("kk24-region") || "at").split(":")[0];
    $$('.nav a[href^="/brueckentage"]').forEach(a => a.textContent = BT(c === "de" ? "de" : "at"));
  }
  // Schnittstelle für „Mein Kalender“ (meinkalender.js)
  window.KK = { get data(){ return DATA; }, state, holidays, bridges, iso, parse, add, today, isoWeek: d => isoWeek(d), fmt, months, BT, regionLabel,
    refreshBands(){ if (DATA) renderBands(); } };

  function bind(){
    document.addEventListener("change", e => {
      const t = e.target;
      if (t.matches("[data-country]")){ state.country = t.value; state.region = ""; fillRegions(); }
      else if (t.matches("[data-region]")) state.region = t.value;
      else if (t.matches("[data-year]")) state.year = +t.value;
      else if (!t.closest("[data-workdays]")) return;
      store.set("kk24-region", `${state.country}:${state.region}`);
      renderAll();
    });
    document.addEventListener("input", e => { if (e.target.matches("[data-budget]")) renderPlanner(); });
    const track = (name, p = {}) => { try { if (typeof window.gtag === "function" && window["ga-disable-G-T00HRG2YVF"] === false) window.gtag("event", name, p); } catch {} };
    document.addEventListener("click", e => {
      if (e.target.closest("[data-ics]")){ ics(); track("feiertage_ics_export", { land: state.country, region: state.region || "alle" }); }
      if (e.target.closest("[data-print]")){ window.print(); track("kalender_drucken"); }
      const yb = e.target.closest("[data-set-year]");
      if (yb){ state.year = +yb.dataset.setYear; renderAll(); }
      const sh = e.target.closest("[data-share]");
      if (sh){
        const msg = $("[data-share-msg]", sh.closest(".planner") || document);
        if (sh.dataset.share === "link") copyTo(shareLink(), msg, "Link kopiert. Er enthält deine Auswahl.");
        else copyTo(resultText(), msg, "Ergebnis als Text kopiert.");
      }
      const buy = e.target.closest("[data-shop-buy]");
      if (buy) track("shop_kaufen_klick", { produkt: buy.dataset.shopBuy });
    });
  }

  async function init(){
    renderKW(); navLabel();
    const root = document.body;
    if (!$("[data-next],[data-bridges],[data-table],[data-planner],[data-band],[data-workdays],[data-mk],[data-print-cal]")) return;
    // Seiten mit fester Region (z. B. Feiertage 2027 Wien) geben sie vor
    const fixed = root.dataset.fixed;
    if (fixed){ const [c,r,y] = fixed.split(":"); state.country = c; state.region = r; if (y) state.year = +y; }
    else {
      const saved = store.get("kk24-region");
      if (saved){ const [c,r] = saved.split(":"); state.country = c; state.region = r; }
      else if ((navigator.language||"").toLowerCase() === "de-de"){ state.country = "de"; state.region = ""; }
      if (root.dataset.year) state.year = +root.dataset.year;
    }
    try {
      const res = await fetch("/data/feiertage.json");
      DATA = await res.json();
    } catch { return; } // ohne Daten bleibt der vorgerenderte Inhalt stehen
    if (!fixed) applyShareParams();
    else { const q = Number(new URLSearchParams(location.search).get("jahr")); if (Number.isInteger(q) && $(`[data-set-year="${q}"]`)) state.year = q; }   // alte Adresse feiertage-2028-<land>
    applyHash();
    window.addEventListener("hashchange", () => { if (applyHash()) fillRegions(); renderAll(); });
    fillRegions(); bind(); renderAll();
  }
  init();
})();
