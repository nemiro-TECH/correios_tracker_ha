/**
 * Correios Tracker Card
 *
 * Servido e carregado automaticamente pela integração correios_tracker
 * (URL: /correios_tracker/correios-tracker-card.js). Não é preciso
 * instalar nada no HACS > Frontend nem adicionar recursos ao Lovelace.
 */

(() => {
  const CARD_VERSION = "0.2.0";
  const DOMAIN = "correios_tracker";
  const DEFAULT_INTERVAL = 120;
  const CODE_REGEX = /^([A-Z]{2}\d{9}[A-Z]{2}|TX[A-Z0-9]+)$/i;

  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[c]);

  const formatDate = (value) => {
    if (!value) return "";
    const d = new Date(String(value).replace(" ", "T"));
    return isNaN(d) ? String(value) : d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  };

  class CorreiosTrackerCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._hass = null;
      this._config = {};
      this._mode = null;          // null | "add" | "edit"
      this._editCode = null;
      this._editDesc = "";
      this._editInterval = DEFAULT_INTERVAL;
      this._formError = "";
      this._typedCode = "";
      this._busy = false;
      this._signature = "";
    }

    static getStubConfig() { return {}; }

    setConfig(config) {
      this._config = config || {};
      this._signature = "";
      if (this._hass) this._render();
    }

    getCardSize() { return 1 + this._getPackages().length * 2; }

    set hass(hass) {
      this._hass = hass;
      // Com o formulário aberto não re-renderiza (preserva o que foi digitado)
      if (this._mode !== null) return;
      // Só re-renderiza quando os pacotes mudam, não a cada mudança de estado do HA
      const sig = JSON.stringify(this._getPackages());
      if (sig === this._signature) return;
      this._signature = sig;
      this._render();
    }

    // Pacotes identificados pelo atributo codigo_objeto (independe do entity_id)
    _getPackages() {
      if (!this._hass) return [];
      const states = Object.values(this._hass.states);

      const delivered = {};
      for (const s of states) {
        if (s.entity_id.startsWith("binary_sensor.") && s.attributes.codigo_objeto) {
          delivered[String(s.attributes.codigo_objeto).toUpperCase()] = s.state === "on";
        }
      }

      const packages = states
        .filter((s) => s.entity_id.startsWith("sensor.") && s.attributes.codigo_objeto)
        .map((s) => {
          const code = String(s.attributes.codigo_objeto).toUpperCase();
          const unavailable = s.state === "unavailable" || s.state === "unknown";
          return {
            entityId: s.entity_id,
            code,
            name: s.attributes.descricao || code,
            status: unavailable ? "Sem dados no momento" : s.state,
            location: s.attributes.localizacao || "",
            lastUpdate: s.attributes.ultima_atualizacao || "",
            interval: s.attributes.intervalo_atualizacao || DEFAULT_INTERVAL,
            delivered: delivered[code] ?? s.attributes.entregue === true,
          };
        });

      const hide = this._config.hide_delivered === true;
      return packages
        .filter((p) => !(hide && p.delivered))
        .sort((a, b) => a.delivered - b.delivered || a.name.localeCompare(b.name));
    }

    _openForm(mode, pkg = null) {
      this._mode = mode;
      this._editCode = pkg ? pkg.code : null;
      this._editDesc = pkg ? pkg.name : "";
      this._editInterval = pkg ? pkg.interval : DEFAULT_INTERVAL;
      this._formError = "";
      this._typedCode = "";
      this.shadowRoot.innerHTML = ""; // descarta campos de um formulário anterior
      this._render();
      this.shadowRoot.getElementById(mode === "add" ? "input-code" : "input-desc")?.focus();
    }

    _closeForm() {
      this._mode = null;
      this._editCode = null;
      this._formError = "";
      this._signature = JSON.stringify(this._getPackages());
      this._render();
    }

    async _submitForm() {
      if (this._busy) return;
      const s = this.shadowRoot;
      const code = (this._mode === "edit" ? this._editCode : s.getElementById("input-code")?.value || "")
        .toUpperCase().trim();
      const desc = (s.getElementById("input-desc")?.value || "").trim();
      const interval = parseInt(s.getElementById("input-interval")?.value, 10) || DEFAULT_INTERVAL;

      if (!CODE_REGEX.test(code)) {
        return this._showError("⚠️ Código inválido. Formatos: AA123456789BR ou TX...");
      }
      if (interval < 15 || interval > 10000) {
        return this._showError("⚠️ O intervalo deve estar entre 15 e 10000 minutos.");
      }

      this._busy = true;
      try {
        await this._hass.callService(DOMAIN, "add_package", {
          tracking_code: code,
          description: desc || code,
          scan_interval: interval,
        });
        this._busy = false;
        this._closeForm();
      } catch (e) {
        this._busy = false;
        this._showError("Erro: " + (e?.message || String(e)));
      }
    }

    _showError(msg) {
      this._formError = msg;
      this._render();
    }

    async _removePackage(code) {
      if (!confirm(`Remover o pacote ${code}?`)) return;
      try {
        await this._hass.callService(DOMAIN, "remove_package", { tracking_code: code });
      } catch (e) {
        alert("Erro ao remover: " + (e?.message || String(e)));
      }
    }

    _moreInfo(entityId) {
      this.dispatchEvent(new CustomEvent("hass-more-info", {
        detail: { entityId }, bubbles: true, composed: true,
      }));
    }

    _render() {
      const s = this.shadowRoot;
      const isAdd = this._mode === "add";
      const isEdit = this._mode === "edit";
      const formOpen = isAdd || isEdit;
      const packages = this._getPackages();
      const title = this._config.title ?? "📦 Correios Tracker";

      // Preserva o que foi digitado antes de substituir o HTML
      if (formOpen) {
        const codeEl = s.getElementById("input-code");
        const descEl = s.getElementById("input-desc");
        const intEl = s.getElementById("input-interval");
        if (codeEl) this._typedCode = codeEl.value;
        if (descEl) this._editDesc = descEl.value;
        if (intEl) this._editInterval = parseInt(intEl.value, 10) || this._editInterval;
      } else {
        this._typedCode = "";
      }

      s.innerHTML = `
  <style>
    :host { display: block; }
    ha-card { padding: 16px; }
    .header { display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; gap:8px; }
    .title  { font-size:17px; font-weight:600; color:var(--primary-text-color); }
    .btn-add { background:var(--primary-color); color:var(--text-primary-color,#fff); border:none;
               border-radius:20px; padding:6px 14px; font-size:13px; cursor:pointer; }
    .btn-add:hover { opacity:.85; }
    .pkg-list { display:flex; flex-direction:column; gap:10px; margin-top:4px; }
    .pkg-card { border-radius:12px; padding:12px 14px; border:1px solid var(--divider-color,#eee);
                display:flex; flex-direction:column; gap:4px; cursor:pointer; }
    .pkg-top  { display:flex; align-items:flex-start; justify-content:space-between; gap:8px; }
    .pkg-info { flex:1; min-width:0; }
    .pkg-name { font-weight:600; font-size:14px; color:var(--primary-text-color); overflow-wrap:anywhere; }
    .pkg-code { font-size:11px; color:var(--secondary-text-color); font-family:monospace; }
    .pkg-status { font-size:13px; color:var(--primary-text-color); margin-top:2px; }
    .pkg-meta { font-size:11px; color:var(--secondary-text-color); display:flex; gap:10px; flex-wrap:wrap; margin-top:2px; }
    .badge { padding:2px 10px; border-radius:12px; font-size:11px; font-weight:600; white-space:nowrap; }
    .badge-delivered { background:rgba(67,160,71,.18); color:var(--success-color,#2e7d32); }
    .badge-transit   { background:rgba(255,167,38,.2); color:var(--warning-color,#b26a00); }
    .actions { display:flex; gap:4px; align-items:center; flex-shrink:0; }
    .btn-icon { background:none; border:none; cursor:pointer; border-radius:6px; padding:3px 6px;
                font-size:15px; line-height:1; color:var(--secondary-text-color); }
    .btn-icon:hover { background:var(--divider-color,#eee); }
    .btn-icon.danger:hover { background:var(--error-color,#c00); color:#fff; }
    .empty { text-align:center; color:var(--secondary-text-color); padding:20px 0; font-size:14px; }
    .form-box { background:var(--secondary-background-color,#f5f5f5); border-radius:12px; padding:14px;
                margin-bottom:12px; display:flex; flex-direction:column; gap:10px; }
    .form-title { font-weight:600; font-size:14px; color:var(--primary-text-color); }
    .form-box label { font-size:12px; color:var(--secondary-text-color); display:block; margin-bottom:3px; }
    .form-box input { width:100%; box-sizing:border-box; padding:8px 10px; border:1px solid var(--divider-color,#ccc);
                      border-radius:8px; font-size:14px; background:var(--card-background-color,#fff);
                      color:var(--primary-text-color); }
    .edit-hint { font-size:12px; color:var(--secondary-text-color); }
    .form-actions { display:flex; gap:8px; justify-content:flex-end; }
    .btn-confirm { background:var(--primary-color); color:var(--text-primary-color,#fff); border:none;
                   border-radius:8px; padding:8px 18px; cursor:pointer; font-size:13px; }
    .btn-cancel  { background:none; border:1px solid var(--divider-color,#ccc); border-radius:8px;
                   padding:8px 14px; cursor:pointer; font-size:13px; color:var(--primary-text-color); }
    .error-msg { color:var(--error-color,#c00); font-size:12px; }
  </style>
  <ha-card>
    <div class="header">
      <div class="title">${esc(title)}</div>
      <button class="btn-add" id="btn-toggle">${formOpen ? "✕ Cancelar" : "＋ Adicionar"}</button>
    </div>

    ${formOpen ? `
    <div class="form-box">
      <div class="form-title">${isEdit ? `✏️ Editar — ${esc(this._editCode)}` : "➕ Novo pacote"}</div>
      ${isAdd ? `
      <div>
        <label for="input-code">Código de rastreamento *</label>
        <input id="input-code" placeholder="AA123456789BR ou TX..." maxlength="30" autocomplete="off"
               value="${esc(this._typedCode)}" />
      </div>` : `
      <div class="edit-hint">Código: <strong>${esc(this._editCode)}</strong></div>`}
      <div>
        <label for="input-desc">${isEdit ? "Apelido" : "Apelido (opcional)"}</label>
        <input id="input-desc" placeholder="ex: Celular AliExpress" value="${esc(this._editDesc)}" />
      </div>
      <div>
        <label for="input-interval">Intervalo de atualização (minutos)</label>
        <input id="input-interval" type="number" value="${esc(this._editInterval)}" min="15" max="10000" />
      </div>
      ${this._formError ? `<div class="error-msg">${esc(this._formError)}</div>` : ""}
      <div class="form-actions">
        <button class="btn-cancel" id="btn-cancel">Cancelar</button>
        <button class="btn-confirm" id="btn-confirm">${isEdit ? "💾 Salvar" : "Adicionar"}</button>
      </div>
    </div>` : ""}

    <div class="pkg-list">
      ${packages.length === 0
        ? (formOpen ? "" : `<div class="empty">Nenhum pacote monitorado.<br>Clique em <b>＋ Adicionar</b> para começar.</div>`)
        : packages.map((pkg) => `
        <div class="pkg-card" data-entity="${esc(pkg.entityId)}">
          <div class="pkg-top">
            <div class="pkg-info">
              <div class="pkg-name">${esc(pkg.name)}</div>
              <div class="pkg-code">${esc(pkg.code)}</div>
            </div>
            <div class="actions">
              <span class="badge ${pkg.delivered ? "badge-delivered" : "badge-transit"}">
                ${pkg.delivered ? "✅ Entregue" : "🚚 Em trânsito"}
              </span>
              <button class="btn-icon edit-btn" data-code="${esc(pkg.code)}" title="Editar">✏️</button>
              <button class="btn-icon danger remove-btn" data-code="${esc(pkg.code)}" title="Remover">✕</button>
            </div>
          </div>
          <div class="pkg-status">${esc(pkg.status || "—")}</div>
          <div class="pkg-meta">
            ${pkg.location ? `<span>📍 ${esc(pkg.location)}</span>` : ""}
            ${pkg.lastUpdate ? `<span>🕐 ${esc(formatDate(pkg.lastUpdate))}</span>` : ""}
          </div>
        </div>`).join("")}
    </div>
  </ha-card>`;

      s.getElementById("btn-toggle").addEventListener("click", () =>
        formOpen ? this._closeForm() : this._openForm("add"));
      s.getElementById("btn-cancel")?.addEventListener("click", () => this._closeForm());
      s.getElementById("btn-confirm")?.addEventListener("click", () => this._submitForm());
      s.querySelectorAll(".form-box input").forEach((el) =>
        el.addEventListener("keydown", (e) => { if (e.key === "Enter") this._submitForm(); }));

      s.querySelectorAll(".pkg-card").forEach((el) =>
        el.addEventListener("click", () => this._moreInfo(el.dataset.entity)));
      s.querySelectorAll(".edit-btn").forEach((btn) =>
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          const pkg = this._getPackages().find((p) => p.code === btn.dataset.code);
          if (pkg) this._openForm("edit", pkg);
        }));
      s.querySelectorAll(".remove-btn").forEach((btn) =>
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          this._removePackage(btn.dataset.code);
        }));
    }
  }

  // Evita erro "already been defined" se o cartão antigo (repositório separado,
  // instalado via HACS > Frontend) ainda estiver registrado como recurso.
  if (!customElements.get("correios-tracker-card")) {
    customElements.define("correios-tracker-card", CorreiosTrackerCard);

    window.customCards = window.customCards || [];
    window.customCards.push({
      type: "correios-tracker-card",
      name: "Correios Tracker Card",
      description: "Lista, adiciona, edita e remove encomendas do Correios Tracker.",
      preview: true,
      documentationURL: "https://github.com/nemiro-TECH/correios_tracker_ha",
    });

    console.info(
      `%c CORREIOS-TRACKER-CARD %c v${CARD_VERSION} `,
      "color: #004b82; background: #FFD200; font-weight: 700;",
      "color: white; background: #004b82; font-weight: 700;"
    );
  }
})();
