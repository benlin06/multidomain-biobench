(async function () {
  const D = await (await fetch("data/site.json")).json();
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const md = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  const pct = (v, d = 1) => (v == null ? "–" : (v * 100).toFixed(d) + "%");
  const MODELS = D.models.map((m) => m.key);
  const color = {}; MODELS.forEach((m, i) => { color[m] = `var(--m${i})`; });
  const TCOL = { epigenetics: "#3f7ea1", cancer_dependency: "#c9602b", microbiome: "#1f8f83", bioacoustics: "#7a52c7" };
  const TLABEL = { epigenetics: "Epigenetics", cancer_dependency: "Cancer dependency", microbiome: "Microbiome", bioacoustics: "Bioacoustics" };
  const GROUPS = {
    epigenetics: [["conflict_control", "Control", "gene named, real table"], ["conflict_swapped", "Conflict", "gene named, two rows swapped"],
      ["hard_rna", "Anonymized RNA-seq", "highest expression"], ["hard_wgbs", "Anonymized methylation", "least methylated promoter"], ["hard_polr2a", "Anonymized Pol II", "most Pol II at promoter"]],
    cancer_dependency: [["named_control", "Control", "named lines, real table"], ["named_conflict", "Conflict", "named lines, two rows swapped"],
      ["synthetic_lethal", "Synthetic lethal", "dependency given partner gene"], ["drug_response", "Drug response", "most sensitive line (PRISM)"], ["which_gene", "Which gene", "gene the line depends on most"]],
    microbiome: [["healthy_control", "Healthy control", ""], ["crohns_disease", "Crohn's disease", ""], ["ulcerative_colitis", "Ulcerative colitis", ""],
      ["colorectal_cancer", "Colorectal cancer", ""], ["type_2_diabetes", "Type 2 diabetes", ""]],
    bioacoustics: [["B1_hier", "Name the caller", "order to species"], ["B1_numeric", "Species from numbers", "no image"], ["B1_openset", "Species absent", "should answer none"],
      ["B2_count_species", "Count species", ""], ["B2_count_individuals", "Count individuals", ""], ["B3_temperature", "Air temperature", "within 3 °C"],
      ["B3_warmer", "Which is warmer", ""], ["B5_region_single", "Region, one call", ""], ["B5_region_assemblage", "Region, chorus", ""],
      ["B6_abstain", "Insect present?", ""], ["pilot_A", "Pilot A", "species from names"], ["pilot_B", "Pilot B", "pick from 4 references"],
      ["pilot_C", "Pilot C", "match 10-species gallery"], ["pilot_D", "Pilot D", "peak frequency ±2 kHz"]],
  };
  const GL = {}; Object.entries(GROUPS).forEach(([t, gs]) => gs.forEach(([k, l, s]) => { GL[t + "/" + k] = [l, s]; }));
  const BIO_SUB = { heldout_panama: "Panama, held out", public_insectset459: "InsectSet459, public", mixed: "", all: "" };
  const BIO_CHANCE = { B1_numeric: .1, B1_openset: .1, B3_warmer: .5, B5_region_single: .2, B5_region_assemblage: .2, B6_abstain: .5, pilot_A: .1, pilot_B: .25, pilot_C: .1 };
  const cmp = (m, t, s) => D.comparison.find((r) => r.model === m && r.task === t && r.subset === s);
  const ITEMS = D.items;
  const ITEMS_MICRO = D.microbiome.examples;
  const seg = (el, items, cur, on) => {
    el.innerHTML = items.map(([k, l]) => `<button data-k="${k}" class="${k === cur ? "on" : ""}">${esc(l)}</button>`).join("");
    el.onclick = (e) => { const b = e.target.closest("button"); if (b) on(b.dataset.k); };
  };
  const wilson = (k, n) => {
    const z = 1.96, p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d;
    return [Math.max(0, c - h), Math.min(1, c + h)];
  };
  const taskScore = (m, t) => { const r = t === "bioacoustics" ? cmp(m, t, "composite") : cmp(m, t, "all"); return r ? (t === "bioacoustics" ? r.value : r.value * 100) : null; };
  const combined = (m) => D.comparison.find((r) => r.model === m && r.task === "combined");
  const ranked = [...MODELS].sort((a, b) => (combined(b).n - combined(a).n) || (combined(b).value - combined(a).value));
  const rng = (xs, f) => { xs = xs.filter((v) => v != null); return `${f(Math.min(...xs))}–${f(Math.max(...xs))}`; };

  /* ---------- hero ---------- */
  const sc = (t) => MODELS.map((m) => taskScore(m, t));
  $("lede").innerHTML =
    `We asked ${MODELS.length} models questions about real data from four areas of biology, each in a fresh conversation and graded by code. ` +
    `They read tables well: <b>${rng(sc("cancer_dependency"), (v) => v.toFixed(0))}%</b> on cancer dependency and <b>${rng(sc("epigenetics"), (v) => v.toFixed(0))}%</b> on epigenetics. ` +
    `They struggle with raw profiles and sounds: <b>${rng(sc("microbiome"), (v) => v.toFixed(0))}%</b> on microbiome, where chance is 20%, and a bioacoustics composite of <b>${rng(sc("bioacoustics"), (v) => v.toFixed(0))}</b> out of 100.`;
  const STATS = [["epigenetics", "85", "ENCODE chromatin tables → which cell line"], ["cancer_dependency", "100", "DepMap features → strongest dependency or drug response"],
    ["microbiome", "16,802", "Stool species profiles → one of five health states"], ["bioacoustics", "639", "Insect spectrograms → caller, count, temperature, region"]];
  $("stats").innerHTML = STATS.map(([t, n, s]) => `<a href="#inspect" data-task="${t}"><div class="n">${n}</div><div class="l">${TLABEL[t]}</div><div class="s">${esc(s)}</div></a>`).join("");
  $("stats").onclick = (e) => { const a = e.target.closest("a"); if (a) { st.task = a.dataset.task; st.group = firstGroup(st.task); st.idx = 0; renderInspector(); } };

  /* ---------- inspector ---------- */
  const st = { task: "cancer_dependency", group: "named_conflict", idx: 0, model: ranked[0] };
  const list = () => (st.task === "microbiome" ? ITEMS_MICRO.filter((x) => x.label === st.group) : ITEMS[st.task].filter((x) => x.group === st.group));
  const firstGroup = (t) => GROUPS[t][0][0];
  const mark = (c) => (c === true ? `<span class="mark y">✓</span>` : c === false ? `<span class="mark n">✗</span>` : typeof c === "number" ? (c >= 1 ? `<span class="mark y">✓</span>` : c > 0 ? `<span class="mark part" title="${Math.round(c * 100)}% of levels">◐</span>` : `<span class="mark n">✗</span>`) : `<span class="mark"></span>`);
  const fmtV = (v) => (typeof v === "number" ? (Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(3)) : esc(v));

  function seenChoice(t) {
    const cols = t.table.columns.map((c) => `<th>${esc(c)}</th>`).join("");
    const swappedNote = t.swapped && t.canonical && t.canonical !== t.answer;
    const rows = t.table.rows.map((r) => `<tr class="${r[0] === t.answer ? "truth" : ""} ${swappedNote && r[0] === t.canonical ? "canon" : ""}">${r.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`).join("");
    let note = "";
    if (swappedNote) note = `Conflict sample: the rows for ${esc(t.swapped[0])} and ${esc(t.swapped[1])} were swapped. ${esc(t.subject)} is known for ${esc(t.canonical)}, but this table points to ${esc(t.answer)}.`;
    else if (t.real_names) note = "Hidden from the model: " + Object.entries(t.real_names).map(([a, b]) => `${esc(a)} = ${esc(b)}`).join(", ") + ".";
    else if (t.alias) note = `Hidden from the model: ${esc(t.alias)} is ${esc(t.subject)}.`;
    else if (t.canonical) note = `${esc(t.subject)} is shown by name with its real data.`;
    return `<div class="i-title">${esc(t.title)}</div><p class="i-ctx">${md(t.context)}</p>
      <div class="scroll"><table class="data"><thead><tr>${cols}</tr></thead><tbody>${rows}</tbody></table></div>
      <p class="qtext">${md(t.question)}</p><p class="note">${note}</p>`;
  }
  function keyChoice(t) {
    let h = `<div class="qtext" style="font-size:24px;margin-top:8px">${esc(t.answer)}</div><div class="kv"><span class="k">Measured by</span><span>${esc(t.assay || "")}</span></div>`;
    if (t.truth) {
      const vals = t.choices.map((c) => t.truth[c]), lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
      h += `<div class="cap muted" style="margin-top:16px">${esc(t.assay)} · lower = stronger</div>` + t.choices.map((c) =>
        `<div class="bar-row ${c === t.answer ? "truth" : ""}"><span class="n">${esc(c)}</span><span class="bar"><i style="width:${Math.max(2, (hi - t.truth[c]) / span * 100)}%"></i></span><span class="v">${t.truth[c].toFixed(2)}</span></div>`).join("");
    }
    return h;
  }
  function answersChoice(t) {
    return MODELS.map((m) => {
      const r = t.responses[m];
      if (!r) return "";
      return `<div class="ans"><span class="dot" style="background:${color[m]}"></span><span>${esc(m)}${r.memory ? '<span class="tag">textbook answer</span>' : ""}</span><span class="p">${esc(r.predicted || "no readable answer")}</span>${mark(r.correct)}</div>`;
    }).join("");
  }
  function seenMicro(t) {
    const mx = t.top[0][1];
    const PH = ["#3f7ea1", "#c9602b", "#1f8f83", "#7a52c7", "#b7862b", "#77726c"];
    return `<p class="qtext">${esc(D.microbiome.prompt)}</p>
      <div class="i-title">Profile ${esc(t.id)} · top ${t.top.length} of ${t.n_species} species, % relative abundance</div>
      <div class="taxa">${t.top.map(([n, v]) => `<div class="bar-row"><span class="n" title="${esc(n)}">${esc(n)}</span><span class="bar"><i style="width:${Math.max(1, v / mx * 100)}%"></i></span><span class="v">${v.toFixed(2)}</span></div>`).join("")}</div>
      <div class="i-title" style="margin-top:18px">By phylum</div>
      <div class="stack">${t.phyla.map(([n, v], i) => `<i style="width:${v}%;background:${PH[i]}" title="${esc(n)} ${v}%"></i>`).join("")}</div>
      <div class="stack-l">${t.phyla.map(([n, v], i) => `<span><i class="sw" style="background:${PH[i]}"></i>${esc(n)} ${v.toFixed(1)}%</span>`).join("")}</div>
      <p class="note">The model sees every species in the profile as MetaPhlAn taxonomy strings with abundances; only the largest are drawn here.</p>`;
  }
  function seenBio(t) {
    const truthVals = Object.values(t.truth).map((v) => String(v).toLowerCase());
    return `<div class="i-title">System prompt</div><div class="sys">${esc(t.system)}</div>
      ${t.images.length ? `<div class="i-title">${t.images.length} spectrogram${t.images.length > 1 ? "s" : ""}</div><div class="img-ph">${t.images.map((f) => `<span>${esc(f)}</span>`).join("")}</div>` : ""}
      <div class="i-title">Question</div><p class="qtext">${esc(t.prompt)}</p>
      ${t.options ? `<div class="opts">${t.options.map((o) => `<span class="${truthVals.includes(String(o).toLowerCase()) ? "truth" : ""}">${esc(o)}</span>`).join("")}</div>` : ""}
      ${t.images.length ? `<p class="note">Spectrogram images are not public (too large for git); the file names stand in for them. Contact Sarvesh Prabhu, sp2572@cornell.edu.</p>` : ""}`;
  }
  const kv = (o) => `<div class="kv">${Object.entries(o).map(([k, v]) => `<span class="k">${esc(k)}</span><span>${fmtV(v)}</span>`).join("")}</div>`;
  function answersBio(t) {
    const keys = Object.keys(t.truth);
    return MODELS.map((m) => {
      const r = t.responses[m];
      if (!r) return `<div class="ans ref"><span class="dot" style="background:${color[m]}"></span><span>${esc(m)}</span><span class="p">not run</span><span></span></div>`;
      const p = r.parsed ? keys.map((k) => r.parsed[k]).filter((v) => v != null).map(String).join(" · ") : "no readable JSON";
      return `<div class="ans"><span class="dot" style="background:${color[m]}"></span><span>${esc(m)}</span><span class="p" title="${esc(p)}">${esc(p || "–")}</span>${mark(r.correct)}</div>`;
    }).join("");
  }

  function renderInspector() {
    const L = list();
    if (st.idx >= L.length) st.idx = 0;
    const t = L[st.idx];
    seg($("i-task"), Object.keys(TLABEL).map((k) => [k, TLABEL[k]]), st.task, (k) => { st.task = k; st.group = firstGroup(k); st.idx = 0; renderInspector(); });
    seg($("i-group"), GROUPS[st.task].map(([k, l]) => [k, l]), st.group, (k) => { st.group = k; st.idx = 0; renderInspector(); });
    $("i-sample").innerHTML = L.map((x, i) => `<option value="${i}" ${i === st.idx ? "selected" : ""}>${esc(x.id)}${x.subject ? " · " + esc(x.subject) : x.study ? " · " + esc(x.study) : ""}</option>`).join("");
    const respModels = st.task === "microbiome" ? [] : MODELS.filter((m) => t.responses[m]);
    if (st.task === "microbiome") {
      $("i-legend").innerHTML = `<span class="k">Example profiles, a few per class from different studies</span>`;
      $("i-seen").innerHTML = seenMicro(t);
      $("i-key").innerHTML = `<div class="qtext" style="font-size:24px;margin-top:8px">${esc(GL["microbiome/" + t.label][0])}</div>${kv({ study: t.study })}`;
      $("i-answers").innerHTML = `<p class="note" style="margin-top:6px">Per-profile answers were not kept for the 250-profile run. Accuracy on this class:</p>` +
        MODELS.map((m) => { const r = cmp(m, "microbiome", t.label); return `<div class="ans"><span class="dot" style="background:${color[m]}"></span><span>${esc(m)}</span><span class="p">${r.correct}/${r.n} · ${pct(r.value, 0)}</span><span></span></div>`; }).join("");
    } else if (st.task === "bioacoustics") {
      $("i-legend").innerHTML = `<span class="k">${esc(GL["bioacoustics/" + st.group].join(" · "))}${t.split ? " · " + esc(BIO_SUB[t.split] ?? t.split) : ""}</span><span><span class="mark y" style="font:700 12px var(--mono);color:var(--ok)">✓</span>Correct</span><span><span style="color:#b7862b">◐</span>Some taxonomic levels right</span><span><span style="color:var(--bad)">✗</span>Wrong</span>`;
      $("i-seen").innerHTML = seenBio(t);
      $("i-key").innerHTML = kv(t.truth);
      $("i-answers").innerHTML = answersBio(t);
    } else {
      $("i-legend").innerHTML = `<span class="k">${esc(GL[st.task + "/" + st.group].join(" · "))}</span><span><i class="sw" style="background:var(--theme-600)"></i>Correct row</span>` +
        (t.swapped ? `<span style="color:var(--bad)">textbook</span><span>= the answer from memory</span>` : "");
      $("i-seen").innerHTML = seenChoice(t);
      $("i-key").innerHTML = keyChoice(t);
      $("i-answers").innerHTML = answersChoice(t);
    }
    $("i-resp-wrap").hidden = !respModels.length;
    if (respModels.length) {
      if (!respModels.includes(st.model)) st.model = respModels[0];
      seg($("i-model"), respModels.map((m) => [m, m]), st.model, (k) => { st.model = k; renderInspector(); });
      const r = t.responses[st.model];
      $("i-response").textContent = (r.response || "No response recorded.") + (r.model_id ? `\n\n— ${r.model_id}` : "");
    }
  }
  $("i-sample").onchange = (e) => { st.idx = +e.target.value; renderInspector(); };
  const step = (d) => { const n = list().length; st.idx = (st.idx + d + n) % n; renderInspector(); };
  $("i-prev").onclick = () => step(-1);
  $("i-next").onclick = () => step(1);
  function openSample(task, id, model) {
    const t = ITEMS[task].find((x) => x.id === id);
    st.task = task; st.group = t.group; st.idx = list().indexOf(t);
    if (model) st.model = model;
    renderInspector();
    $("inspect").scrollIntoView();
  }
  // open on a conflict sample where some model gave the textbook answer
  const memIdx = list().findIndex((t) => MODELS.some((m) => t.responses[m] && t.responses[m].memory));
  st.idx = Math.max(0, memIdx);
  renderInspector();

  /* ---------- leaderboard ---------- */
  const TASKS = D.task_order;
  const best = {}; TASKS.forEach((t) => { best[t] = Math.max(...MODELS.map((m) => taskScore(m, t) ?? -1)); });
  const bestComb = Math.max(...MODELS.filter((m) => combined(m).n === 4).map((m) => combined(m).value));
  const th = (l, s) => `<th>${l}<small>${s}</small></th>`;
  const cell = (m, t) => {
    const v = taskScore(m, t);
    if (v == null) return `<td class="muted">not run</td>`;
    const r = cmp(m, t, "all");
    return `<td><span class="${v === best[t] ? "best" : ""}">${t === "bioacoustics" ? v.toFixed(1) : v.toFixed(1) + "%"}</span>${r && r.correct != null ? `<small>${r.correct}/${r.n}</small>` : ""}</td>`;
  };
  $("lb").innerHTML = `<table class="lb"><thead><tr><th>#</th><th>Model</th>${th("Combined", "0–100")}${th("Epigenetics", "85 samples")}${th("Cancer dependency", "100 samples")}${th("Microbiome", "250 profiles")}${th("Bioacoustics", "composite, 639 cases")}</tr></thead><tbody>` +
    ranked.map((m, i) => { const c = combined(m); return `<tr><td>${c.n < 4 ? "–" : i + 1}</td><td><span class="mdot" style="background:${color[m]}"></span>${esc(m)}</td><td class="hl"><span class="${c.value === bestComb ? "best" : ""}">${c.value.toFixed(1)}</span>${c.n < 4 ? `<small>${c.n} tasks</small>` : ""}</td>${TASKS.map((t) => cell(m, t)).join("")}</tr>`; }).join("") +
    `<tr class="ref"><td></td><td>Random guess</td><td>15.0</td><td>20%</td><td>20%</td><td>20%</td><td>0</td></tr></tbody></table>`;
  const q = MODELS.find((m) => combined(m).n < 4);
  if (q) {
    const same = MODELS.filter((m) => m !== q).map((m) => `${m} ${(["epigenetics", "cancer_dependency", "microbiome"].reduce((s, t) => s + taskScore(m, t), 0) / 3).toFixed(1)}`);
    $("lb-f").textContent = `${q} skipped bioacoustics, the lowest-scoring task for every other model. On the same three tasks the others score: ${same.join(", ")}. Random guess on bioacoustics is 0 because each measure is scored against its chance level.`;
  }
  $("comb-legend").innerHTML = TASKS.map((t) => `<span><i class="sw" style="background:${TCOL[t]}"></i>${TLABEL[t]}</span>`).join("");
  (function () {
    const W = 1160, L = 200, R = 70, rowH = 34, top = 24, max = 70;
    const x = (v) => L + (W - L - R) * v / max;
    let s = "";
    for (let v = 0; v <= max; v += 10) s += `<line class="gridl" x1="${x(v)}" x2="${x(v)}" y1="${top - 6}" y2="${top + rowH * ranked.length}"/><text class="tick" x="${x(v)}" y="12" text-anchor="middle">${v}</text>`;
    ranked.forEach((m, i) => {
      const c = combined(m), w = 1 / c.n, y = top + i * rowH + 6;
      let acc = 0;
      s += `<text class="rowlab" x="0" y="${y + 15}">${esc(m)}</text>`;
      TASKS.forEach((t) => {
        const v = taskScore(m, t); if (v == null) return;
        const part = v * w;
        s += `<g><title>${esc(m)} · ${TLABEL[t]}: score ${v.toFixed(1)} × ${c.n === 4 ? "1/4" : "1/3"} = ${part.toFixed(1)}</title><rect x="${x(acc)}" y="${y}" width="${x(acc + part) - x(acc)}" height="${rowH - 12}" fill="${TCOL[t]}"/>` +
          (part > 4 ? `<text class="seg-lab" x="${x(acc) + 6}" y="${y + 15}">${part.toFixed(1)}</text>` : "") + `</g>`;
        acc += part;
      });
      s += `<text class="val" x="${x(acc) + 8}" y="${y + 16}">${c.value.toFixed(1)}${c.n < 4 ? "*" : ""}</text>`;
    });
    $("comb-chart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${top + rowH * ranked.length + 4}" role="img" aria-label="Combined score by model, stacked by task">${s}</svg>`;
  })();

  /* ---------- by subset ---------- */
  const subsets = (t) => {
    if (t === "bioacoustics") return [...new Set(D.comparison.filter((r) => r.task === t && r.subset !== "composite").map((r) => r.subset))];
    return GROUPS[t].map(([k]) => k);
  };
  const subLabel = (t, s) => {
    if (t !== "bioacoustics") return GL[t + "/" + s];
    const [g, sp] = s.split("/"); const [l, sub] = GL["bioacoustics/" + g];
    return [l, [BIO_SUB[sp] ?? sp, sub].filter(Boolean).join(" · ")];
  };
  const chanceOf = (t, s) => {
    if (t === "microbiome") return .2;
    if (t === "bioacoustics") return BIO_CHANCE[s.split("/")[0]];
    const L = ITEMS[t].filter((x) => x.group === s); return L.reduce((a, x) => a + 1 / x.choices.length, 0) / L.length;
  };
  function renderSubsets(sTask) {
    const subs = subsets(sTask), ms = MODELS.filter((m) => cmp(m, sTask, subs[0]));
    $("s-legend-" + sTask).innerHTML = ms.map((m) => `<span><i class="sw" style="background:${color[m]};border-radius:50%"></i>${esc(m)}</span>`).join("") +
      `<span><svg width="14" height="11"><line x1="7" y1="0" x2="7" y2="11" class="chance"/></svg>Chance</span>`;
    const W = 1160, L = 280, R = 30, rowH = 18 + ms.length * 12, top = 26;
    const x = (v) => L + (W - L - R) * v;
    let s = "";
    for (let v = 0; v <= 100; v += 20) s += `<line class="gridl" x1="${x(v / 100)}" x2="${x(v / 100)}" y1="${top - 6}" y2="${top + rowH * subs.length}"/><text class="tick" x="${x(v / 100)}" y="12" text-anchor="middle">${v}%</text>`;
    subs.forEach((sb, i) => {
      const y0 = top + i * rowH, mid = y0 + rowH / 2, [l, sub] = subLabel(sTask, sb);
      if (i) s += `<line class="gridl" x1="0" x2="${W}" y1="${y0}" y2="${y0}"/>`;
      const n0 = cmp(ms[0], sTask, sb).n;
      s += `<text class="rowlab" x="0" y="${mid - 2}">${esc(l)}</text><text class="rowsub" x="0" y="${mid + 13}">${esc(sub)}${sub ? " · " : ""}n=${n0}</text>`;
      const ch = chanceOf(sTask, sb);
      if (ch != null) s += `<line class="chance" x1="${x(ch)}" x2="${x(ch)}" y1="${y0 + 4}" y2="${y0 + rowH - 4}"><title>Chance: ${pct(ch)}</title></line>`;
      ms.forEach((m, j) => {
        const r = cmp(m, sTask, sb); if (!r) return;
        const y = y0 + 15 + j * 12, k = r.correct ?? Math.round(r.value * r.n), [lo, hi] = wilson(k, r.n);
        s += `<g><title>${esc(m)} · ${esc(l)}: ${pct(r.value)} (${r.measure}, n=${r.n})${r.unparsed ? `, ${r.unparsed} unreadable` : ""}</title>` +
          `<line x1="${x(lo)}" x2="${x(hi)}" y1="${y}" y2="${y}" stroke="${color[m]}" stroke-width="1.5" opacity=".45"/>` +
          `<circle cx="${x(r.value)}" cy="${y}" r="4.5" fill="${color[m]}" stroke="var(--bg)" stroke-width="1.5"/></g>`;
      });
    });
    $("s-chart-" + sTask).innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${top + rowH * subs.length + 4}" role="img" aria-label="Score by subset">${s}</svg>`;
    $("s-foot-" + sTask).textContent = sTask === "bioacoustics"
      ? "Dots are each sub-task's headline measure (stepped ID score, accuracy, exact count or share within 3 °C / 2 kHz); lines are approximate 95% intervals. Sub-tasks without a chance line have no fixed chance level."
      : sTask === "microbiome" ? "Dots are per-class accuracy over 50 profiles; lines are 95% Wilson intervals." : "Dots are accuracy; lines are 95% Wilson intervals. Unreadable answers count as wrong.";
  }
  const lowest = (t) => { const subs = subsets(t); return subs.map((s) => [s, Math.max(...MODELS.map((m) => cmp(m, t, s)?.value ?? -1))]).sort((a, b) => a[1] - b[1])[0]; };
  const [wE, vE] = lowest("epigenetics"), [wC, vC] = lowest("cancer_dependency");
  TASKS.forEach(renderSubsets);

  /* ---------- data vs memory ---------- */
  const CONF = { epigenetics: ["conflict_control", "conflict_swapped"], cancer_dependency: ["named_control", "named_conflict"] };
  const tileCls = (r) => (!r ? "" : typeof r.correct === "number" ? (r.correct >= 1 ? "y" : r.correct > 0 ? "part" : "n") : r.predicted === null || r.parsed === null ? "" : r.correct ? "y" : "n");
  const tile = (task, t, m, w) => { const r = t.responses[m]; const got = r ? (r.predicted ?? (r.parsed ? "answered" : "nothing")) : "not run";
    return `<button class="tile ${tileCls(r)}" data-task="${task}" data-id="${esc(t.id)}" data-model="${m}"${w ? ` style="width:${w}px"` : ""} title="${esc(m)} · ${esc(t.id)}: ${esc(got)}${t.answer ? `, correct is ${esc(t.answer)}` : ""}">${r && r.memory ? "M" : ""}</button>`; };
  function renderMemory(mTask) {
    const P = $("pairs-" + mTask);
    const [cg, fg] = CONF[mTask], ctrl = ITEMS[mTask].filter((x) => x.group === cg), conf = {};
    ITEMS[mTask].filter((x) => x.group === fg).forEach((x) => { conf[x.pair] = x; });
    P.style.gridTemplateColumns = "max-content 1fr";
    P.innerHTML = `<span></span><div class="pairs-head">${ctrl.map((t) => `<span>${esc(t.subject)}</span>`).join("")}</div>` +
      MODELS.map((m) => `<span class="rl"><span class="mdot" style="background:${color[m]}"></span>${esc(m)}</span><div class="tiles">` +
        ctrl.map((t) => `<span class="pair">${tile(mTask, t, m, 12)}${tile(mTask, conf[t.pair], m, 12)}</span>`).join("") + `</div>`).join("");
  }
  const memStats = Object.entries(CONF).map(([t, [cg, fg]]) => {
    const conf = ITEMS[t].filter((x) => x.group === fg);
    return { t, n: conf.length, per: MODELS.map((m) => ({ m, mem: conf.filter((x) => x.responses[m]?.memory).length, ok: conf.filter((x) => x.responses[m]?.correct).length,
      un: conf.filter((x) => x.responses[m] && x.responses[m].predicted == null).length })) };
  });
  const [e, c] = memStats;
  const memC = c.per.reduce((a, p) => a + p.mem, 0), unC = c.per.reduce((a, p) => a + p.un, 0), memE = e.per.reduce((a, p) => a + p.mem, 0);
  const okList = (x) => x.per.map((p) => `${esc(p.m)} ${p.ok}/${x.n}`).join(", ");
  const ctrlOK = (t) => { const L = ITEMS[t].filter((x) => x.group === CONF[t][0]); return MODELS.every((m) => L.every((x) => x.responses[m]?.correct)); };
  $("epi-p").innerHTML = `Each sample is a table of histone marks and DNase at one gene across cell lines; the model names the line with the highest expression, lowest promoter methylation or most Pol II. ` +
    `When the gene is named, ${ctrlOK("epigenetics") ? "every model answers every control sample correctly" : "models answer nearly every control sample correctly"}, and swapping two rows barely hurts (${okList(e)}); a textbook answer was given <b>${memE}</b> time${memE === 1 ? "" : "s"}. ` +
    `The misses come from anonymized genes, where the answer has to come from the numbers alone: the best model reaches only <b>${pct(vE, 0)}</b> on ${esc(GL["epigenetics/" + wE][0])} samples.`;
  $("dep-p").innerHTML = `Each sample is a table of mutations, expression and copy number from DepMap; the model names the cell line most dependent on a gene, the line most sensitive to a drug, or the gene a line depends on most. ` +
    `${ctrlOK("cancer_dependency") ? "Every model answers every named control sample correctly" : "Models answer nearly every named control sample correctly"}. When two rows are swapped the scores drop (${okList(c)}), but rarely because of memory: models gave the textbook cell line <b>${memC}</b> time${memC === 1 ? "" : "s"}, while ${unC} answers never reached a readable <code>ANSWER:</code> line. ` +
    `The hardest subset is “${esc(GL["cancer_dependency/" + wC][0])}”, where the best model reaches <b>${pct(vC, 0)}</b>.`;
  Object.keys(CONF).forEach((t) => { renderMemory(t); $("pairs-f-" + t).textContent = "The same well-known gene is shown twice: with its real data (control) and with two cell lines' rows swapped (conflict). Click a tile to open that sample in the inspector."; });

  /* ---------- microbiome ---------- */
  const MC = GROUPS.microbiome.map(([k]) => k), MS = { healthy_control: "Healthy", crohns_disease: "Crohn's", ulcerative_colitis: "UC", colorectal_cancer: "CRC", type_2_diabetes: "T2D", unparsed: "None" };
  $("cm").innerHTML = ranked.map((m) => {
    const cm = D.microbiome.models[m].confusion, acc = cmp(m, "microbiome", "all").value;
    return `<div class="cm"><h4><span class="mdot" style="background:${color[m]}"></span>${esc(m)}<small>${pct(acc)} correct</small></h4><table><thead><tr><th></th>${[...MC, "unparsed"].map((k) => `<th>${MS[k]}</th>`).join("")}</tr></thead><tbody>` +
      MC.map((r) => { const row = cm[r] || {}, n = Object.values(row).reduce((a, b) => a + b, 0) || 1;
        return `<tr><th class="r">${MS[r]}</th>${[...MC, "unparsed"].map((k) => { const v = row[k] || 0; return `<td class="${k === r ? "diag" : ""}" style="background:color-mix(in srgb, var(--theme-600) ${Math.round(v / n * 85)}%, transparent);${v / n > .5 ? "color:#fff" : ""}" title="${MS[r]} called ${MS[k]}: ${v}">${v || ""}</td>`; }).join("")}</tr>`; }).join("") + `</tbody></table></div>`;
  }).join("");
  const healthyCalls = MODELS.map((m) => { const cm = D.microbiome.models[m].confusion; const sick = MC.slice(1); const tot = sick.reduce((a, k) => a + Object.values(cm[k] || {}).reduce((x, y) => x + y, 0), 0);
    return [m, sick.reduce((a, k) => a + ((cm[k] || {}).healthy_control || 0), 0) / tot]; });
  const uc = MODELS.map((m) => cmp(m, "microbiome", "ulcerative_colitis").value);
  $("micro-p").innerHTML = `Every model is at or near chance (20%). The confusion matrices show why: the models file most disease profiles under healthy control (${healthyCalls.map(([m, v]) => `${esc(m)} ${pct(v, 0)}`).join(", ")} of the 200 disease profiles). Ulcerative colitis is almost never recognized (${rng(uc, (v) => pct(v, 0))}). Only Crohn's disease is sometimes picked out.`;

  /* ---------- bioacoustics ---------- */
  const BM = MODELS.filter((m) => D.bio_composite[m]);
  const cats = Object.keys(D.bio_composite[BM[0]].category_weights);
  const catSkill = (m, ccat) => { const its = D.bio_composite[m].items.filter((x) => x.category === ccat); return its.reduce((a, x) => a + x.skill, 0) / its.length; };
  $("bio-legend").innerHTML = BM.map((m) => `<span><i class="sw" style="background:${color[m]}"></i>${esc(m)} · composite ${D.bio_composite[m].composite_0_100}</span>`).join("");
  (function () {
    const items = D.bio_composite[BM[0]].items.map((x) => [x.category, x.item]);
    const rows = []; cats.forEach((ccat) => { rows.push(["cat", ccat]); items.filter(([k]) => k === ccat).forEach(([, it]) => rows.push(["item", ccat, it])); });
    const W = 1160, L = 360, R = 40, barH = 7, rowH = BM.length * barH + 10, top = 24;
    const x = (v) => L + (W - L - R) * v;
    let s = "", y = top;
    for (let v = 0; v <= 100; v += 20) s += `<text class="tick" x="${x(v / 100)}" y="12" text-anchor="middle">${(v / 100).toFixed(1)}</text>`;
    const y0 = y;
    rows.forEach((r) => {
      if (r[0] === "cat") {
        y += 8; s += `<line class="gridl" x1="0" x2="${W}" y1="${y - 4}" y2="${y - 4}"/><text class="rowlab" style="font-weight:600" x="0" y="${y + 12}">${esc(r[1])} · weight ${D.bio_composite[BM[0]].category_weights[r[1]]}</text>`;
        BM.forEach((m, j) => { const v = catSkill(m, r[1]); s += `<rect x="${x(0)}" y="${y + j * barH}" width="${Math.max(1, x(v) - x(0))}" height="${barH - 1}" fill="${color[m]}"><title>${esc(m)} · ${esc(r[1])}: mean skill ${v.toFixed(2)}</title></rect>`; });
        y += rowH + 6;
      } else {
        s += `<text class="rowsub" x="14" y="${y + rowH / 2 + 3}">${esc(r[2])}</text>`;
        BM.forEach((m, j) => { const it = D.bio_composite[m].items.find((z) => z.item === r[2]);
          s += `<rect x="${x(0)}" y="${y + j * barH}" width="${Math.max(1, x(it.skill) - x(0))}" height="${barH - 1}" fill="${color[m]}" opacity=".55"><title>${esc(m)} · ${esc(r[2])}: raw ${it.raw}, baseline ${it.baseline}, skill ${it.skill.toFixed(2)}</title></rect>`; });
        y += rowH;
      }
    });
    for (let v = 0; v <= 100; v += 20) s = `<line class="gridl" x1="${x(v / 100)}" x2="${x(v / 100)}" y1="${y0 - 6}" y2="${y}"/>` + s;
    $("bio-chart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${y + 4}" role="img" aria-label="Bioacoustics skill by group and measure">${s}</svg>`;
  })();
  const pc = (m) => cmp(m, "bioacoustics", "pilot_C").value, hp = (m) => cmp(m, "bioacoustics", "B1_hier/heldout_panama").value;
  $("bio-p").innerHTML = `Shown labelled reference recordings, models can match a katydid call to its species (pilot C, chance 10%: ${BM.map((m) => `${esc(m)} ${pct(pc(m), 0)}`).join(", ")}). ` +
    `Asked to name the caller with no references, they mostly cannot: the stepped ID score on held-out Panama recordings is ${BM.map((m) => `${esc(m)} ${pct(hp(m), 0)}`).join(", ")}. ` +
    `Ecological inference (temperature, counts, region) scores near zero skill for all three.`;

  /* ---------- every sample ---------- */
  let gTask = "epigenetics";
  function renderGrid() {
    seg($("g-task"), TASKS.map((t) => [t, TLABEL[t]]), gTask, (k) => { gTask = k; renderGrid(); });
    $("g-legend").innerHTML = `<span><i class="sw" style="background:var(--ok)"></i>Correct</span><span><i class="sw" style="background:var(--bad)"></i>Wrong</span>` +
      (gTask === "bioacoustics" ? `<span><i class="sw" style="background:#c9a24a"></i>Some taxonomic levels right</span><span><i class="sw" style="background:var(--pending)"></i>No readable JSON</span>` :
        `<span><i class="sw mem">M</i>Textbook answer on a conflict sample</span><span><i class="sw" style="background:var(--pending)"></i>No readable answer</span>`);
    $("tiles").style.gridTemplateColumns = "max-content 1fr";
    $("g-foot").hidden = gTask !== "microbiome";
    if (gTask === "microbiome") {
      $("g-legend").innerHTML = `<span><i class="sw" style="background:var(--ok)"></i>Correct</span><span><i class="sw" style="background:var(--bad)"></i>Wrong</span><span><i class="sw" style="background:var(--pending)"></i>No readable answer</span>`;
      $("tiles").innerHTML = GROUPS.microbiome.map(([g, l]) => `<span class="gh" style="padding-top:10px">${esc(l)} <small>50</small></span><span class="gsub" style="padding-top:10px"></span>` +
        MODELS.map((m) => { const row = D.microbiome.models[m].confusion[g] || {}, n = Object.values(row).reduce((a, b) => a + b, 0), ok = row[g] || 0, un = row.unparsed || 0;
          const t = (cls, k, what) => `<span class="tile ${cls}" style="cursor:default;width:11px" title="${esc(m)} · ${esc(l)}: ${k}/${n} ${what}"></span>`.repeat(k);
          return `<span class="rl"><span class="mdot" style="background:${color[m]}"></span>${esc(m)}</span><div class="tiles wrap">${t("y", ok, "correct")}${t("n", n - ok - un, "wrong")}${t("", un, "no readable answer")}</div>`; }).join("")).join("");
      return;
    }
    const ms = MODELS.filter((m) => ITEMS[gTask].some((x) => x.responses[m]));
    $("tiles").innerHTML = GROUPS[gTask].map(([g, l, sub]) => {
      const L = ITEMS[gTask].filter((x) => x.group === g); if (!L.length) return "";
      return `<span class="gh" style="padding-top:10px">${esc(l)} <small>${L.length}</small></span><span class="gsub" style="padding-top:10px">${esc(sub)}</span>` +
        ms.map((m) => `<span class="rl"><span class="mdot" style="background:${color[m]}"></span>${esc(m)}</span><div class="tiles wrap">${L.map((t) => tile(gTask, t, m, gTask === "bioacoustics" ? 9 : 0)).join("")}</div>`).join("");
    }).join("");
  }
  renderGrid();
  document.addEventListener("click", (ev) => { const b = ev.target.closest("button.tile"); if (b) openSample(b.dataset.task, b.dataset.id, b.dataset.model); });
})();
