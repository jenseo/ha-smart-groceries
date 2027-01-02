import { LitElement, css, html, nothing, type PropertyValues } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { live } from "lit/directives/live.js";
import { repeat } from "lit/directives/repeat.js";
import { mdiClose, mdiDotsVertical, mdiPlus, mdiSilverwareForkKnife } from "@mdi/js";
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
    return html`<li
      class="choice"
      @click=${(event: Event) => {
        // The checkbox and the menu take care of taps on themselves.
        if (!(event.target as Element).closest("ha-checkbox, ha-dropdown")) this._tick(meal);
      }}
    >
      <ha-checkbox
        .checked=${live(this._ticked.has(meal.id))}
        .accessibleLabel=${meal.name}
        @change=${() => this._tick(meal)}
      ></ha-checkbox>
      <span>${meal.name} <small>(${meal.items.length})</small></span>
      <ha-dropdown
        placement="bottom-end"
        @wa-select=${(event: CustomEvent<{ item: HTMLElement }>) => {
          if (event.detail.item.dataset.action === "delete") this._delete(meal);
          else this._edit(meal);
        }}
      >
        <ha-icon-button
          slot="trigger"
          .label=${fill(this.texts.menu_for, { item: meal.name })}
          .path=${mdiDotsVertical}
        ></ha-icon-button>
        <ha-dropdown-item data-action="edit">${this.texts.edit}</ha-dropdown-item>
        <ha-dropdown-item data-action="delete" variant="danger">
          ${this.texts.delete}
        </ha-dropdown-item>
      </ha-dropdown>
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
          (item) => html`<li>
            <span>${item}</span>
            <ha-icon-button
              .label=${fill(this.texts.remove_line, { item })}
              .path=${mdiClose}
              @click=${() => {
                this._tooMany = false;
                this._draft = { ...draft, items: draft.items.filter((other) => other !== item) };
              }}
            ></ha-icon-button>
          </li>`,
        )}
      </ul>
      ${
        this._tooMany
          ? html`<small class="too-many">
              ${fill(this.texts.only_first_lines, { count: String(ITEMS_IN_MEAL) })}
            </small>`
          : nothing
      }
      <ha-input
        .placeholder=${this.texts.add_item}
        enterkeyhint="done"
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
          @click=${this._addTyped}
        ></ha-icon-button>
      </ha-input>
      <div class="answers">
        <ha-button appearance="plain" @click=${this._closeDraft}>${this.texts.cancel}</ha-button>
        <ha-button
          appearance="filled"
          .disabled=${!draft.name.trim() || !(draft.items.length || this._typed.trim())}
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
    const item = this._typed.trim();
    this._typed = "";
    if (item) this._addItems([item]);
  }

  /** Several lines are added at once. All else is pasted as usual. */
  private _pasted(event: ClipboardEvent): void {
    const items = itemsInLines(event.clipboardData?.getData("text/plain") ?? "");
    if (!items.length) return;
    event.preventDefault();
    this._addItems(items);
  }

  /** What is written the same as another is left out. */
  private _addItems(added: string[]): void {
    const items = [...new Set([...this._draft!.items, ...added])];
    this._tooMany = items.length > ITEMS_IN_MEAL;
    this._draft = { ...this._draft!, items: items.slice(0, ITEMS_IN_MEAL) };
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
      align-items: center;
      display: flex;
      font-size: var(--ha-font-size-l, 16px);
      gap: var(--ha-space-3, 12px);
      min-height: 56px;
      padding-inline: var(--ha-space-4, 16px) var(--ha-space-1, 4px);
      position: relative;
    }

    li + li::before {
      border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      content: "";
      inset-inline: var(--ha-space-4, 16px);
      position: absolute;
      top: 0;
    }

    .choice {
      cursor: pointer;
    }

    li span {
      flex-grow: 1;
      min-width: 0;
      overflow-wrap: anywhere;
    }

    small {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-s, 12px);
    }

    ha-icon-button {
      color: var(--secondary-text-color);
    }

    .draft li {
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
