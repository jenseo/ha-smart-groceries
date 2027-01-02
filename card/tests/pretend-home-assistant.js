// The parts of Home Assistant that the card uses, in their simplest form.
// It knows nothing about stores. It shows what a test sends, and remembers what the
// card asks for. Like the integration, it only counts the checked-off items unless the
// card asks for them.

const define = (tag, connected) =>
  customElements.define(
    tag,
    class extends HTMLElement {
      connectedCallback() {
        connected?.call(this);
      }
    },
  );

const property = (tag, name, changed) =>
  Object.defineProperty(customElements.get(tag).prototype, name, {
    get() {
      return this[`_${name}`];
    },
    set(value) {
      this[`_${name}`] = value;
      changed.call(this, value);
    },
  });

define("ha-card");
define("ha-svg-icon");
define("ha-alert", function () {
  this.setAttribute("role", "alert");
});
define("ha-button", function () {
  if (!this.hasAttribute("href")) this.setAttribute("role", "button");
  else this.setAttribute("role", "link");
});
property("ha-button", "disabled", function (value) {
  this.setAttribute("aria-disabled", String(!!value));
});

define("ha-checkbox", function () {
  if (this.input) return;
  this.input = document.createElement("input");
  this.input.type = "checkbox";
  this.input.checked = !!this._checked;
  this.input.disabled = !!this._disabled;
  this.input.setAttribute("aria-label", this._accessibleLabel ?? "");
  this.input.addEventListener("change", (event) => {
    event.stopPropagation();
    this._checked = this.input.checked;
    this.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
  });
  this.attachShadow({ mode: "open" }).append(this.input);
});
property("ha-checkbox", "checked", function (value) {
  if (this.input) this.input.checked = value;
});
property("ha-checkbox", "disabled", function (value) {
  if (this.input) this.input.disabled = value;
});
property("ha-checkbox", "accessibleLabel", function (value) {
  this.input?.setAttribute("aria-label", value);
});

// Closed until its trigger is clicked. Items are only found by role when it is open.
define("ha-dropdown", function () {
  if (this.shadowRoot) return;
  this.attachShadow({ mode: "open" }).innerHTML =
    `<slot name="trigger"></slot><div hidden><slot></slot></div>`;
  const menu = this.shadowRoot.querySelector("div");
  this.shadowRoot
    .querySelector("[name=trigger]")
    .addEventListener("click", () => {
      if (menu.hidden) this.dispatchEvent(new Event("wa-show", { bubbles: true }));
      menu.hidden = !menu.hidden;
    });
  menu.addEventListener("click", (event) => {
    const item = event.target.closest("ha-dropdown-item");
    if (item.querySelector("[slot=submenu]")) {
      item.shadowRoot.querySelector("div").hidden = false;
      return;
    }
    menu.hidden = true;
    this.dispatchEvent(new CustomEvent("wa-select", { detail: { item } }));
  });
});
// Those in a submenu are shown when the item they are in is clicked.
// Like the real one, it only knows that it has a submenu if it has one when it is added.
define("ha-dropdown-item", function () {
  this.setAttribute("role", "menuitem");
  this.tabIndex = -1;
  if (this.shadowRoot) return;
  if (this.querySelector(":scope > [slot=submenu]")) this.setAttribute("aria-haspopup", "menu");
  this.attachShadow({ mode: "open" }).innerHTML =
    `<slot></slot><div hidden><slot name="submenu"></slot></div>`;
});
define("ha-icon-button", function () {
  if (this.shadowRoot) return;
  const button = document.createElement("button");
  button.setAttribute("aria-label", this.label ?? "");
  button.style.cssText = "height: 48px; width: 48px";
  this.attachShadow({ mode: "open", delegatesFocus: true }).append(button);
});
property("ha-icon-button", "label", function (value) {
  this.shadowRoot?.querySelector("button").setAttribute("aria-label", value);
});

// Its value is that of the text field inside, which is named by its placeholder.
define("ha-input", function () {
  if (this.shadowRoot) return;
  const input = document.createElement("input");
  input.placeholder = this.placeholder ?? "";
  input.value = this._valueBefore ?? "";
  this.attachShadow({ mode: "open", delegatesFocus: true }).append(
    input,
    Object.assign(document.createElement("slot"), { name: "end" }),
  );
});
Object.defineProperty(customElements.get("ha-input").prototype, "value", {
  get() {
    return this.shadowRoot?.querySelector("input").value ?? this._valueBefore;
  },
  set(value) {
    // It can be given one before it is on the page.
    if (this.shadowRoot) this.shadowRoot.querySelector("input").value = value;
    else this._valueBefore = value;
  },
});

window.asked = [];
window.messages = [];
window.answer = true;
window.failing = new Map();
// Answers that wait until a test lets them come, by what was asked for.
window.held = new Map();
window.release = (name) => {
  for (const answer of window.held.get(name) ?? []) answer();
  window.held.delete(name);
};
window.answers = {};
// What changes in the list because the card asked for something.
window.changes = {};
window.loadCardHelpers = async () => ({
  createCardElement: (config) => {
    window.loaded = config.type;
    return document.createElement("div");
  },
  showConfirmationDialog: async (_element, dialog) => {
    window.dialog = dialog;
    return window.answer;
  },
  // What the user types, or null if they cancel.
  showPromptDialog: async (_element, dialog) => {
    window.dialog = dialog;
    // Left open, so that a test can look at it.
    if (dialog.textBelowInput) {
      const shown = document.createElement("div");
      shown.setAttribute("role", "dialog");
      shown.append(dialog.textBelowInput);
      document.body.append(shown);
    }
    return window.typed;
  },
});
document.addEventListener("hass-notification", (event) => {
  window.messages.push(event.detail.message);
  window.notification = event.detail;
});

const listeners = new Set();
let subscriptions = [];
const ask = async (name, data) => {
  window.asked.push([name, data]);
  if (window.held.has(name)) {
    await new Promise((answer) => window.held.get(name).push(answer));
  }
  if (window.failing.has(name)) throw window.failing.get(name);
  if (window.changes[name]) window.send(window.changes[name]);
  return window.answers[name];
};
const connection = {
  connected: true,
  addEventListener: (_type, listener) => listeners.add(listener),
  removeEventListener: (_type, listener) => listeners.delete(listener),
  subscribeMessage: async (callback, message, options) => {
    if (options?.resubscribe !== false) throw new Error("Not supported here");
    const { type, ...data } = message;
    await ask(type, data);
    const subscription = { callback, ...data };
    subscriptions.push(subscription);
    if (window.view) callback(shownIn(subscription, window.view));
    return async () => {
      subscriptions = subscriptions.filter((other) => other !== subscription);
    };
  },
};

window.hass = {
  language: "en",
  user: { is_admin: true },
  connection,
  states: {
    "todo.groceries": {
      state: "0",
      attributes: { supported_features: 15 },
    },
  },
  callWS: ({ type, ...data }) => ask(type, data),
  callService: (domain, service, data, target) =>
    ask(`${domain}.${service}`, { ...data, ...target }),
  loadBackendTranslation: async (category, integration) => (key) =>
    key === `component.${integration}.${category}.store_removed.message`
      ? "Den butiken finns inte längre"
      : "",
};

const shownIn = (subscription, view) =>
  subscription.with_checked_off || !view.items
    ? view
    : { ...view, items: view.items.filter((item) => !item.completed) };

window.subscribedTo = () => subscriptions.map(({ entity_id }) => entity_id);
window.send = (view) => {
  window.view = view;
  for (const subscription of subscriptions) {
    subscription.callback(shownIn(subscription, view));
  }
};
window.reconnect = () => {
  connection.connected = true;
  subscriptions = [];
  for (const listener of listeners) listener();
};
window.showCard = (changes = {}, config = { entity: "todo.groceries" }) => {
  window.hass = { ...window.hass, ...changes };
  const card = document.createElement("smart-groceries-card");
  card.setConfig({ type: "custom:smart-groceries-card", ...config });
  card.hass = window.hass;
  document.body.replaceChildren(card);
  window.card = card;
};
