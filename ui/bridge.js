/**
 * Copyright (C) 2026 Mr-Aurevo-X
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
(function (global) {
  "use strict";

  let api = null;
  let jobBusy = false;

  function $(sel) {
    return document.querySelector(sel);
  }

  function $$(sel) {
    return Array.from(document.querySelectorAll(sel));
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(
      /[&<>"']/g,
      (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]
    );
  }

  function uiLang() {
    return String(document.documentElement.lang || "fr").toLowerCase().startsWith("en") ? "en" : "fr";
  }

  let backendPatterns = null;

  function templateRegex(tpl) {
    const parts = tpl.split("{}").map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    return new RegExp(`^${parts.join("([\\s\\S]*?)")}$`);
  }

  /** Text without accents: sessions saved by older versions hold a few French messages without them. */
  const fold = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "");

  /** Show a backend or host message in the UI language (table in i18n.js). */
  function trBackend(msg) {
    const text = String(msg == null ? "" : msg);
    const table = (global.SoftTunesI18n && global.SoftTunesI18n.BACKEND_MESSAGES) || [];
    if (!backendPatterns) {
      backendPatterns = table.map(([en, fr]) => ({ en, fr, reEn: templateRegex(en), reFr: templateRegex(fr) }));
    }
    const want = uiLang();
    for (const p of backendPatterns) {
      const m = text.match(p.reEn) || text.match(p.reFr) || (fold(text) === fold(p.fr) && [text]);
      if (!m) continue;
      const values = m.slice(1);
      let i = 0;
      return (want === "en" ? p.en : p.fr).replace(/\{\}/g, () => trBackend(values[i++] || ""));
    }
    return text;
  }

  function log(msg, cls) {
    const el = $("#log");
    if (!el) return;
    const line = document.createElement("div");
    if (cls) line.className = cls;
    line.textContent = `[${new Date().toLocaleTimeString()}] ${trBackend(msg)}`;
    el.appendChild(line);
    el.scrollTop = el.scrollHeight;
  }

  function setStatus(t) {
    const el = $("#sideStatus");
    if (el) el.textContent = trBackend(t);
  }

  function setProgress(pct, detail) {
    const bar = $("#progBar");
    const label = $("#progLabel");
    if (bar) bar.style.width = `${Math.max(0, Math.min(100, pct))}%`;
    if (label) label.textContent = detail ? `${pct}% — ${trBackend(detail)}` : pct ? `${pct}%` : "";
  }

  async function waitApi(retries = 120) {
    for (let i = 0; i < retries; i++) {
      const a = global.pywebview && global.pywebview.api;
      // pywebview injects api:{} first, then fills methods async (_createApi).
      // Returning too early → "api.run is not a function".
      if (
        a &&
        (typeof a.run === "function" ||
          typeof a.start_action === "function" ||
          typeof a.prepare_action === "function")
      ) {
        return a;
      }
      await new Promise((r) => setTimeout(r, 50));
    }
    return null;
  }

  function needsAdminMessage(res, hint) {
    if (res && res.data && res.data.needsAdmin) return hint || res.error || "Admin required";
    if (res && /admin required/i.test(String(res.error || ""))) return hint || res.error;
    return null;
  }

  function hostCall(name) {
    if (!api) throw new Error("API host indisponible");
    const fn = api[name];
    if (typeof fn !== "function") {
      throw new Error(`API host pas prêt (${name}). Relance SoftTunes.`);
    }
    return fn.apply(api, Array.prototype.slice.call(arguments, 1));
  }

  async function run(action, payload) {
    if (!api) throw new Error("API host indisponible");
    const body = payload || {};
    let token = null;
    if (typeof api.prepare_action === "function") {
      try {
        const prep = await api.prepare_action(action, body);
        if (prep && prep.ok && prep.token) token = prep.token;
        else if (prep && prep.need_confirm === false && prep.ok === false && /non gatee/i.test(String(prep.error || ""))) {
          /* read-only action — no token */
        } else if (prep && !prep.ok && prep.error && !/non gatee/i.test(String(prep.error))) {
          throw new Error(prep.error || "Confirmation refusée");
        }
      } catch (e) {
        if (!/non gatee/i.test(String(e && e.message))) throw e;
      }
    }
    const res =
      token != null
        ? await hostCall("run", action, body, token)
        : await hostCall("run", action, body);
    if (!res || !res.ok) {
      const adm = needsAdminMessage(res);
      if (adm) {
        setStatus(adm);
        throw new Error(adm);
      }
      throw new Error((res && res.error) || "Échec");
    }
    return res.data;
  }

  async function runJob(action, payload) {
    if (!api) throw new Error("API host indisponible");
    // Wait instead of failing when a Home refresh and a scan overlap.
    if (jobBusy) {
      const waitStart = Date.now();
      while (jobBusy && Date.now() - waitStart < 180000) {
        await new Promise((r) => setTimeout(r, 150));
      }
      if (jobBusy) throw new Error("Action déjà en cours");
    }
    jobBusy = true;
    setProgress(0, action);
    try {
      const body = payload || {};
      let token = null;
      if (typeof api.prepare_action === "function") {
        const prep = await api.prepare_action(action, body);
        if (prep && prep.ok && prep.token) {
          token = prep.token;
        } else if (prep && !prep.ok && prep.error && !/non gatee/i.test(String(prep.error || ""))) {
          throw new Error(prep.error || "Confirmation refusée");
        }
      }
      const start =
        token != null
          ? await hostCall("start_action", action, body, token)
          : await hostCall("start_action", action, body);
      if (!start || !start.ok) {
        const adm = needsAdminMessage(start);
        if (adm) {
          setStatus(adm);
          throw new Error(adm);
        }
        throw new Error((start && start.error) || "start_action failed");
      }
      for (;;) {
        await new Promise((r) => setTimeout(r, 200));
        const prog = await hostCall("get_action_progress");
        const d = (prog && prog.data) || {};
        setProgress(d.percent || 0, d.detail || d.phase || "");
        if (d.done && !d.running) {
          if (d.error) throw new Error(d.error);
          break;
        }
      }
      const result = await hostCall("get_action_result");
      if (!result || !result.ok) throw new Error((result && result.error) || "Échec");
      return result.data;
    } finally {
      jobBusy = false;
      setProgress(0, "");
    }
  }

  global.SoftTunesBridge = {
    trBackend,
    get api() {
      return api;
    },
    setApi(value) {
      api = value;
    },
    get jobBusy() {
      return jobBusy;
    },
    set jobBusy(value) {
      jobBusy = value;
    },
    $,
    $$,
    esc,
    log,
    setStatus,
    setProgress,
    waitApi,
    run,
    runJob,
    needsAdminMessage,
  };
})(typeof window !== "undefined" ? window : globalThis);
