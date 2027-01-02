"use strict";

var state = { sessionId: "", payload: null, pending: null };

function $(id) { return document.getElementById(id); }

async function api(path, options) {
  const opts = options || {};
  const init = { method: opts.method || "GET", headers: {} };
  if (opts.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  }
  const resp = await fetch(path, init);
  const data = await resp.json();
  if (!resp.ok) { throw new Error(data.error || ("请求失败 " + resp.status)); }
  return data;
}

function setText(id, text) { $(id).textContent = text; }

async function loadSessions() {
  const data = await api("/api/sessions");
  const sel = $("session-select");
  sel.innerHTML = "";
  (data.sessions || []).forEach(function (id) {
    const opt = document.createElement("option");
    opt.value = id; opt.textContent = id;
    sel.appendChild(opt);
  });
  if (state.sessionId) { sel.value = state.sessionId; }
}

async function newSession() {
  const data = await api("/api/sessions", { method: "POST" });
  state.sessionId = data.session_id;
  state.payload = data;
  await loadSessions();
  $("session-select").value = state.sessionId;
  render();
}

async function openSession(id) {
  if (!id) return;
  state.sessionId = id;
  state.payload = await api("/api/sessions/" + encodeURIComponent(id));
  render();
}

async function deleteSession() {
  if (!state.sessionId) return;
  if (!confirm("删除会话 " + state.sessionId + " ?")) return;
  await api("/api/sessions/" + encodeURIComponent(state.sessionId), { method: "DELETE" });
  state.sessionId = ""; state.payload = null;
  await loadSessions();
  render();
}

function readFileAsBase64(file) {
  return new Promise(function (resolve, reject) {
    const reader = new FileReader();
    reader.onload = function () { resolve(String(reader.result).split(",")[1] || ""); };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

async function previewShot() {
  const file = $("file-input").files[0];
  if (!file) { alert("请先选择一张截图"); return; }
  const b64 = await readFileAsBase64(file);
  const data = await api("/api/preview", {
    method: "POST",
    body: { image_base64: b64, filename: file.name, ocr_text: $("ocr-text").value }
  });
  state.pending = data;
  renderIssues(data.issues || []);
  setText("result-summary",
    "截图 " + data.screenshot.observation_id + " (" + data.screenshot.width + "x" +
    data.screenshot.height + ", " + data.screenshot.format + ") 识别完成, 请在下方核对并确认。");
}

async function addObservation() {
  if (!state.sessionId) { await newSession(); }
  const body = { ocr_text: $("ocr-text").value };
  const file = $("file-input").files[0];
  if (file) { body.image_base64 = await readFileAsBase64(file); body.filename = file.name; }
  if (!body.image_base64 && !body.ocr_text) { alert("请先上传截图或填写 OCR 文本"); return; }
  const data = await api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/observations",
                         { method: "POST", body: body });
  state.payload = data;
  render();
}

async function confirmField(path, value) {
  const data = await api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/confirm",
                         { method: "POST", body: { path: path, value: value } });
  state.payload = data;
  render();
}

async function clearField(path) {
  const data = await api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/clear",
                         { method: "POST", body: { path: path } });
  state.payload = data;
  render();
}

async function submitManual() {
  let payload;
  try { payload = JSON.parse($("manual-json").value || "{}"); }
  catch (e) { alert("手动录入内容不是合法 JSON"); return; }
  const data = await api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/manual",
                         { method: "POST", body: payload });
  state.payload = data;
  render();
}

function exportRecord() {
  if (!state.payload) { alert("还没有会话"); return; }
  const blob = new Blob([JSON.stringify(state.payload, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = (state.sessionId || "battle") + ".json";
  a.click();
}

function latestObservation() {
  const obs = state.payload && state.payload.observations;
  return (obs && obs.length) ? obs[obs.length - 1] : null;
}

function fieldValue(path) {
  const overrides = (state.payload && state.payload.overrides) || {};
  if (overrides[path]) return overrides[path];
  const obs = latestObservation();
  if (!obs) return null;
  if (path.indexOf("self.") === 0) {
    const sp = obs.self_spirit; if (!sp) return null;
    const rest = path.slice(5);
    if (rest.indexOf("skills.") === 0) {
      const m = rest.match(/skills\.(\d+)\.(.+)/);
      if (!m) return null;
      const sk = sp.skills[Number(m[1])];
      return sk ? sk[m[2]] : null;
    }
    return sp[rest] || null;
  }
  if (path.indexOf("enemy.") === 0) {
    const sp = obs.enemy_spirit; if (!sp) return null;
    const rest = path.slice(6);
    if (rest.indexOf("skills.") === 0) {
      const m = rest.match(/skills\.(\d+)\.(.+)/);
      if (!m) return null;
      const sk = sp.skills[Number(m[1])];
      return sk ? sk[m[2]] : null;
    }
    return sp[rest] || null;
  }
  if (path === "weather") return obs.weather || null;
  if (path === "scene") return obs.scene || null;
  return null;
}

function renderField(container, path, label) {
  const f = fieldValue(path);
  const row = document.createElement("div");
  row.className = "field";
  const lab = document.createElement("label");
  lab.textContent = label;
  const wrap = document.createElement("div");
  wrap.className = "value";
  const input = document.createElement("input");
  input.type = "text";
  input.value = (f && f.value !== null && f.value !== undefined) ? f.value : "";
  input.placeholder = "UNKNOWN";
  const badge = document.createElement("span");
  badge.className = "badge " + ((f && f.status) || "unknown");
  badge.textContent = (f && f.status) || "unknown";
  const conf = document.createElement("span");
  conf.className = "conf";
  conf.textContent = f ? ("置信度 " + (f.confidence || 0).toFixed(2) +
    (f.confirmed_by_user ? " / 用户已确认" : "")) : "未识别";
  wrap.appendChild(input); wrap.appendChild(badge); wrap.appendChild(conf);
  if (f && f.candidates && f.candidates.length) {
    const cands = document.createElement("span");
    cands.className = "cands";
    cands.textContent = "候选: " + f.candidates.map(function (c) {
      return c.name + "(" + c.score + ")"; }).join("、");
    wrap.appendChild(cands);
  }
  const acts = document.createElement("div");
  const ok = document.createElement("button");
  ok.className = "tiny primary"; ok.textContent = "确认";
  ok.onclick = function () { confirmField(path, input.value); };
  const clr = document.createElement("button");
  clr.className = "tiny"; clr.textContent = "清空";
  clr.onclick = function () { clearField(path); };
  acts.appendChild(ok); acts.appendChild(clr);
  row.appendChild(lab); row.appendChild(wrap); row.appendChild(acts);
  container.appendChild(row);
}

function renderSide(containerId, side) {
  const container = $(containerId);
  container.innerHTML = "";
  const obs = latestObservation();
  const sp = obs ? obs[side + "_spirit"] : null;
  if (!sp) {
    container.innerHTML = "<p class=\"hint\">尚未识别到" +
      (side === "self" ? "我方" : "敌方") + "信息。可上传截图或手动录入。</p>";
    return;
  }
  const prefix = side + ".";
  [["name", "名称"], ["level", "等级"], ["hp", "当前HP"], ["max_hp", "最大HP"],
   ["pp", "当前PP"], ["max_pp", "最大PP"], ["status", "异常状态"], ["buffs", "强化"]].forEach(
    function (pair) { renderField(container, prefix + pair[0], pair[1]); });
  const skillsBox = document.createElement("div");
  skillsBox.className = "skills";
  const h = document.createElement("div");
  h.className = "hint"; h.textContent = "技能 (仅记录画面上出现过的)";
  skillsBox.appendChild(h);
  (sp.skills || []).forEach(function (sk, i) {
    renderField(skillsBox, prefix + "skills." + i + ".name", "技能" + (i + 1));
    renderField(skillsBox, prefix + "skills." + i + ".current_pp", "当前PP");
    renderField(skillsBox, prefix + "skills." + i + ".max_pp", "最大PP");
  });
  container.appendChild(skillsBox);
}

function renderIssues(issues) {
  const box = $("issues");
  box.innerHTML = "";
  (issues || []).forEach(function (it) {
    const div = document.createElement("div");
    div.className = "issue " + it.level;
    div.textContent = "[" + it.level + "] " + (it.side ? it.side + " " : "") +
      it.field + ": " + it.message;
    box.appendChild(div);
  });
}

function renderEvents() {
  const list = $("event-list");
  list.innerHTML = "";
  const events = (state.payload && state.payload.events) || [];
  if (!events.length) {
    list.innerHTML = "<li class=\"empty\">暂无事件。</li>";
    return;
  }
  events.forEach(function (ev) {
    const li = document.createElement("li");
    li.textContent = "[" + ev.at + "] " + (ev.side ? ev.side + " " : "") + ev.kind + ": " +
      ev.description;
    list.appendChild(li);
  });
}

function render() {
  setText("session-id", state.sessionId ? ("会话 " + state.sessionId) : "");
  renderSide("self-panel", "self");
  renderSide("enemy-panel", "enemy");
  const env = $("env-panel");
  env.innerHTML = "";
  renderField(env, "weather", "天气");
  renderField(env, "scene", "场地效果");
  renderEvents();
  renderIssues((state.payload && state.payload.issues) || []);
  const st = state.payload ? state.payload.battle_state_observation : null;
  setText("state-json", st ? JSON.stringify(st, null, 2) : "");
  const confirmList = $("confirm-list");
  confirmList.innerHTML = "";
  const obs = latestObservation();
  if (obs) {
    const div = document.createElement("p");
    div.className = "hint";
    div.textContent = "识别时间 " + obs.created_at + " | 观测 " + obs.observation_id +
      " | 原始文本 " + (obs.raw_texts || []).length + " 行";
    confirmList.appendChild(div);
  }
}

async function init() {
  try {
    const backends = await api("/api/backends");
    setText("backend-info", "可用 OCR 后端: " + JSON.stringify(backends.backends) +
      "，默认 " + backends.default + "。没有 OCR 引擎时请粘贴 OCR 文本或手动录入。");
  } catch (e) { setText("backend-info", "后端信息获取失败: " + e.message); }
  await loadSessions();
  const ids = Array.prototype.slice.call($("session-select").options).map(function (o) {
    return o.value; });
  if (ids.length) { await openSession(ids[ids.length - 1]); }
  $("btn-new-session").onclick = newSession;
  $("btn-delete-session").onclick = deleteSession;
  $("session-select").onchange = function () { openSession(this.value); };
  $("btn-preview").onclick = function () { previewShot().catch(function (e) { alert(e.message); }); };
  $("btn-add-observation").onclick = function () { addObservation().catch(function (e) { alert(e.message); }); };
  $("btn-manual").onclick = function () { submitManual().catch(function (e) { alert(e.message); }); };
  $("btn-export").onclick = exportRecord;
  $("file-input").onchange = function () {
    const f = this.files[0];
    if (!f) return;
    const img = $("preview-img");
    img.src = URL.createObjectURL(f);
    img.style.display = "block";
  };
}

init();
