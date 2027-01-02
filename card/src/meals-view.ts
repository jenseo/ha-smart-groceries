import { LitElement, css, html, nothing, type PropertyValues } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { live } from "lit/directives/live.js";
import { repeat } from "lit/directives/repeat.js";
import { mdiChevronDown, mdiClose, mdiPlus, mdiSilverwareForkKnife } from "@mdi/js";
import type { HomeAssistant, HomeAssistantError, Notification } from "./home-assistant";
import type { Meal } from "./list-view";
import { itemsInLines } from "./pasting";
import { fill, type Texts } from "./texts";

/** How many items a meal can have, ITEMS_IN_MEAL in the integration. */
const ITEMS_IN_MEAL = 50;

/** A meal that is made or changed, which has no id until it is saved. */
interface Draft {
  id?: string;
  name: string;
  items: string[];
}

type Field = HTMLElement & { value: string };

/**
 * All meals, to choose those to add, and to make, change and delete them. They are the
 * same for all lists. It stays while the list is shown, so that what is typed is kept.
 *
 * Sends "meals-chosen" with the ticked meals. They stay ticked until their items have been
 * added, when the card unticks them.
 */
@customElement("smart-groceries-meals")
export class SmartGroceriesMeals extends LitElement {
  @property({ attribute: false }) hass!: HomeAssistant;

  /** The list shown, which those who change meals have to be allowed to change. */
  @property({ attribute: false }) entity!: string;

  @property({ attribute: false }) texts!: Texts;

  @property({ attribute: false }) explain!: (error: HomeAssistantError) => Promise<void>;

  /** Whether it is the view that is shown. The meals are loaded each time it is opened. */
  @property({ attribute: false }) active = false;

  /** Not known until they are loaded. */
  @state() private _meals?: Meal[];

  @state() private _ticked: ReadonlySet<string> = new Set();

  /** The id of the meal whose items are shown. */
  @state() private _opened?: string;

  @state() private _draft?: Draft;

  /** What is in the field for adding an item, which is saved too. */
  @state() private _typed = "";

  @state() private _tooMany = false;

  @state() private _saving = false;

  protected updated(changed: PropertyValues<this>): void {
    if (changed.has("active") && this.active) this._load();
  }

  private async _load(): Promise<void> {
    try {
      const { meals } = await this.hass.callWS<{ meals: Meal[] }>({
        type: "smart_groceries/meal/list",
      });
      this._meals = meals;
      const ids = new Set(meals.map(({ id }) => id));
      this._ticked = new Set([...this._ticked].filter((id) => ids.has(id)));
    } catch (error) {
      await this.explain(error as HomeAssistantError);
    }
  }

  protected render() {
    if (this._draft) return this._renderDraft(this._draft);
    if (!this._meals) return nothing;
    return this._meals.length ? this._renderMeals(this._meals) : this._renderNone();
  }

  private _renderNone() {
    return html`<div class="none">
      <ha-svg-icon .path=${mdiSilverwareForkKnife}></ha-svg-icon>
      <p>${this.texts.no_meals}</p>
      <small>${this.texts.about_meals}</small>
      <ha-button appearance="filled" @click=${() => this._edit()}>
        ${this.texts.new_meal}
      </ha-button>
    </div>`;
  }

  private _renderMeals(meals: Meal[]) {
    return html`<ul aria-label=${this.texts.meals}>
        ${repeat(
          meals,
          ({ id }) => id,
          (meal) => this._renderMeal(meal),
        )}
      </ul>
      <div class="answers">
        <ha-button appearance="plain" @click=${() => this._edit()}>
          <ha-svg-icon slot="start" .path=${mdiPlus}></ha-svg-icon>
          ${this.texts.new_meal}
        </ha-button>
        ${
          this._ticked.size
            ? html`<ha-button appearance="filled" @click=${this._choose}>
                ${this.texts.add_meals}
              </ha-button>`
            : nothing
        }
      </div>`;
  }

  private _renderMeal(meal: Meal) {
    const opened = this._opened === meal.id;
    return html`<li>
      <div class="row">
        <ha-checkbox
          .checked=${live(this._ticked.has(meal.id))}
          .accessibleLabel=${meal.name}
          @change=${() => this._tick(meal)}
        ></ha-checkbox>
        <button
          class="name"
          aria-expanded=${opened ? "true" : "false"}
          @click=${() => (this._opened = opened ? undefined : meal.id)}
        >
          <span>${meal.name} <small>(${meal.items.length})</small></span>
          <ha-svg-icon .path=${mdiChevronDown}></ha-svg-icon>
        </button>
      </div>
      ${
        opened
          ? html`<div class="opened">
              <ul aria-label=${this.texts.items}>
                ${meal.items.map((item) => html`<li>${item}</li>`)}
              </ul>
              <ha-button appearance="plain" @click=${() => this._edit(meal)}>
                ${this.texts.edit}
              </ha-button>
              <ha-button appearance="plain" variant="danger" @click=${() => this._delete(meal)}>
                ${this.texts.delete}
              </ha-button>
            </div>`
          : nothing
      }
    </li>`;
  }

  /** No checkboxes, so that what is shown is what is saved. */
  private _renderDraft(draft: Draft) {
    return html`<div class="draft" ?inert=${this._saving}>
      <ha-input
        class="name"
        .placeholder=${this.texts.name_label}
        .value=${live(draft.name)}
        @input=${(event: Event) => {
          this._draft = { ...draft, name: (event.currentTarget as Field).value };
        }}
      ></ha-input>
      <ul aria-label=${this.texts.items}>
        ${draft.items.map(
          (item, place) => html`<li class="row">
            <input
              aria-label=${`${this.texts.items} ${place + 1}`}
              enterkeyhint="next"
              .value=${live(item)}
              @input=${(event: Event) => {
                const { value } = event.currentTarget as HTMLInputElement;
                this._draft = { ...draft, items: draft.items.with(place, value) };
              }}
              @keydown=${(event: KeyboardEvent) => {
                if (event.key === "Enter" && !event.isComposing) this._newItem.focus();
              }}
            />
            <ha-icon-button
              .label=${fill(this.texts.remove_line, { item })}
              .path=${mdiClose}
              @click=${() => {
                this._tooMany = false;
                this._draft = { ...draft, items: draft.items.toSpliced(place, 1) };
              }}
            ></ha-icon-button>
          </li>`,
        )}
      </ul>
      <ha-input
        class="new"
        .placeholder=${this.texts.add_item}
        enterkeyhint="next"
        .value=${live(this._typed)}
        @input=${(event: Event) => {
          this._typed = (event.currentTarget as Field).value;
        }}
        @keydown=${(event: KeyboardEvent) => {
          if (event.key === "Enter" && !event.isComposing) this._addTyped();
        }}
        @paste=${this._pasted}
      >
        <ha-icon-button
          slot="end"
          .label=${this.texts.add_item}
          .path=${mdiPlus}
          @mousedown=${(event: Event) => {
            // The field keeps the focus, so that the keyboard stays for the next one.
            event.preventDefault();
          }}
          @click=${() => {
            this._addTyped();
            this._newItem.focus();
          }}
        ></ha-icon-button>
      </ha-input>
      ${
        this._tooMany
          ? html`<small class="too-many">
              ${fill(this.texts.only_first_lines, { count: String(ITEMS_IN_MEAL) })}
            </small>`
          : nothing
      }
      <div class="answers">
        <ha-button appearance="plain" @click=${this._closeDraft}>${this.texts.cancel}</ha-button>
        <ha-button
          appearance="filled"
          .disabled=${!draft.name.trim() || ![...draft.items, this._typed].some((item) => item.trim())}
          @click=${this._save}
        >
          ${this.texts.save}
        </ha-button>
      </div>
    </div>`;
  }

  private _tick({ id }: Meal): void {
    const ticked = new Set(this._ticked);
    if (!ticked.delete(id)) ticked.add(id);
    this._ticked = ticked;
  }

  untick(): void {
    this._ticked = new Set();
  }

  private _choose(): void {
    const detail = this._meals!.filter(({ id }) => this._ticked.has(id));
    this.dispatchEvent(new CustomEvent<Meal[]>("meals-chosen", { detail }));
  }

  private _edit(meal: Draft = { name: "", items: [] }): void {
    this._closeDraft();
    this._draft = { ...meal };
  }

  private _closeDraft(): void {
    this._draft = undefined;
    this._typed = "";
    this._tooMany = false;
  }

  private _addTyped(): void {
    const item = this._typed;
    this._typed = "";
    this._addItems([item]);
  }

  /** Several lines are added at once. All else is pasted as usual. */
  private _pasted(event: ClipboardEvent): void {
    const items = itemsInLines(event.clipboardData?.getData("text/plain") ?? "");
    if (!items.length) return;
    event.preventDefault();
    this._addItems(items);
  }

  /** The field for a new item, below the others. */
  private get _newItem(): Field {
    return this.renderRoot.querySelector(".new")!;
  }

  /** What is written the same as another is left out, and so is what has no text. */
  private _addItems(added: string[]): void {
    const all = [...this._draft!.items, ...added].map((item) => item.trim());
    const items = [...new Set(all.filter(Boolean))];
    this._tooMany = items.length > ITEMS_IN_MEAL;
    this._draft = { ...this._draft!, items: items.slice(0, ITEMS_IN_MEAL) };
    // It moves down for each item, and is to stay above the buttons.
    this.updateComplete.then(() => this._draft && this._newItem.scrollIntoView({ block: "nearest" }));
  }

  private async _save(): Promise<void> {
    this._addTyped();
    const { id, name, items } = this._draft!;
    // So that it is not saved without the last one before the user has seen it.
    if (this._tooMany) return;
    this._saving = true;
    if (await this._send({ id, name: name.trim(), items })) this._closeDraft();
    this._saving = false;
  }

  /** Save a meal and show all of them as they are now. Returns whether it worked. */
  private async _send({ id, name, items }: Draft): Promise<boolean> {
    return this._change("save", { ...(id ? { meal: id } : {}), name, items });
  }

  /** With Undo rather than a question first, as it is quicker and just as safe. */
  private async _delete(meal: Meal): Promise<void> {
    if (!(await this._change("delete", { meal: meal.id }))) return;
    const detail: Notification = {
      message: fill(this.texts.meal_deleted, { meal: meal.name }),
      duration: 8000,
      action: { text: this.texts.undo, action: () => this._send(meal) },
    };
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail, bubbles: true, composed: true }),
    );
  }

  private async _change(what: "save" | "delete", data: object): Promise<boolean> {
    try {
      await this.hass.callWS({
        type: `smart_groceries/meal/${what}`,
        entity_id: this.entity,
        ...data,
      });
    } catch (error) {
      await this.explain(error as HomeAssistantError);
      return false;
    }
    await this._load();
    return true;
  }

  static styles = css`
    :host([hidden]) {
      display: none;
    }

    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }

    li {
      position: relative;
    }

    .row {
      align-items: center;
      display: flex;
      font-size: var(--ha-font-size-l, 16px);
      gap: var(--ha-space-3, 12px);
      min-height: 56px;
      padding-inline: var(--ha-space-4, 16px) var(--ha-space-1, 4px);
    }

    li + li::before {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      content: "";
      inset-inline: var(--ha-space-4, 16px);
      position: absolute;
      top: 0;
    }

    .opened li::before {
      content: none;
    }

    button.name {
      align-items: center;
      align-self: stretch;
      background: none;
      border: none;
      color: inherit;
      cursor: pointer;
      display: flex;
      flex-grow: 1;
      font: inherit;
      gap: var(--ha-space-2, 8px);
      min-width: 0;
      padding: 0;
      padding-inline-end: var(--ha-space-3, 12px);
      text-align: start;
    }

    button.name span {
      flex-grow: 1;
      min-width: 0;
      overflow-wrap: anywhere;
    }

    button.name ha-svg-icon {
      color: var(--secondary-text-color);
      flex-shrink: 0;
    }

    [aria-expanded="true"] ha-svg-icon {
      transform: rotate(180deg);
    }

    /* In line with the name. */
    .opened {
      padding-block-end: var(--ha-space-2, 8px);
      padding-inline: calc(var(--ha-space-4, 16px) + 40px) var(--ha-space-4, 16px);
    }

    .opened li {
      color: var(--secondary-text-color);
      overflow-wrap: anywhere;
      padding-block: var(--ha-space-1, 4px);
    }

    /* So that the text of the first button is in line with the items. */
    .opened ha-button:first-of-type {
      margin-inline-start: calc(-1 * var(--ha-space-4, 16px));
    }

    /* Not smaller, since iPhones then zoom in on it. */
    .draft .row input {
      background: none;
      border: none;
      color: inherit;
      flex-grow: 1;
      font: inherit;
      font-size: max(16px, 1em);
      min-height: 48px;
      min-width: 0;
      outline: none;
      padding: 0;
    }

    .draft .row:focus-within {
      background: var(--secondary-background-color);
    }

    .new {
      scroll-margin-bottom: 72px;
    }

    small {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-s, 12px);
    }

    ha-icon-button {
      color: var(--secondary-text-color);
    }

    .draft .row {
      min-height: 48px;
    }

    .draft ha-input {
      display: block;
      padding: var(--ha-space-2, 8px) var(--ha-space-4, 16px);
    }

    .too-many {
      display: block;
      padding-inline: var(--ha-space-4, 16px);
    }

    /* Within reach also below many meals or items. */
    .answers {
      background: var(--ha-card-background, var(--card-background-color, white));
      bottom: 0;
      display: flex;
      gap: var(--ha-space-2, 8px);
      justify-content: flex-end;
      padding: var(--ha-space-2, 8px) var(--ha-space-4, 16px);
      position: sticky;
    }

    .none {
      align-items: center;
      display: flex;
      flex-direction: column;
      gap: var(--ha-space-2, 8px);
      padding: var(--ha-space-6, 24px) var(--ha-space-6, 24px);
      text-align: center;
    }

    .none ha-svg-icon {
      --mdc-icon-size: 56px;
      color: var(--primary-color);
    }

    .none p {
      margin: 0;
    }

    .none small {
      font-size: var(--ha-font-size-m, 14px);
      max-width: 36ch;
    }
  `;
}

declare global {
  interface HTMLElementTagNameMap {
    "smart-groceries-meals": SmartGroceriesMeals;
  }
}
