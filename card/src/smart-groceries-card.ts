import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { live } from "lit/directives/live.js";
import { repeat } from "lit/directives/repeat.js";
import { mdiChevronDown, mdiDeleteSweep } from "@mdi/js";
import {
  CAN_DELETE_ITEMS,
  CAN_UPDATE_ITEMS,
  type HomeAssistant,
} from "./home-assistant";
import { followList, type Item, type ListView } from "./list-view";
import { textsIn } from "./texts";

interface CardConfig {
  type: string;
  entity: string;
}

@customElement("smart-groceries-card")
export class SmartGroceriesCard extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;

  @state() private _config?: CardConfig;

  @state() private _view?: ListView;

  /** Items that are being checked off or brought back, by uid. */
  @state() private _toggling: ReadonlySet<string> = new Set();

  private _stopFollowing?: () => void;

  setConfig(config: CardConfig): void {
    this._config = config;
  }

  protected updated(): void {
    if (!this._stopFollowing && this.hass && this._config) {
      this._stopFollowing = followList(
        this.hass.connection,
        this._config.entity,
        (view) => (this._view = view),
      );
    }
  }

  protected render() {
    return html`<ha-card>
      ${this._renderSections(this._view)}
      ${this._renderCheckedOff(this._view?.items?.filter((item) => item.completed))}
    </ha-card>`;
  }

  private _renderSections(view?: ListView) {
    const store = view?.stores.find(({ id }) => id === view.store);
    return store?.sections.map((section) => {
      const items = view!.items!.filter(
        (item) => !item.completed && item.section === section.id,
      );
      return items.length
        ? html`<section>
            <h2>${section.name}</h2>
            ${this._renderItems(items)}
          </section>`
        : nothing;
    });
  }

  private _renderCheckedOff(items: Item[] = []) {
    return items.length
      ? html`<details>
          <summary>
            ${this._texts.checked_off} (${items.length})
            <ha-svg-icon .path=${mdiChevronDown}></ha-svg-icon>
          </summary>
          ${this._renderItems(items)}
          ${
            this._supports(CAN_DELETE_ITEMS)
              ? html`<ha-button
                  class="clear"
                  appearance="plain"
                  variant="danger"
                  @click=${this._clear}
                >
                  <ha-svg-icon slot="start" .path=${mdiDeleteSweep}></ha-svg-icon>
                  ${this._texts.clear}
                </ha-button>`
              : nothing
          }
        </details>`
      : nothing;
  }

  private _renderItems(items: Item[]) {
    const disabled = !this._supports(CAN_UPDATE_ITEMS);
    return html`<ul>
      ${repeat(
        items,
        (item) => item.uid,
        (item) => html`
          <li>
            <div
              class="check"
              @click=${(event: Event) => {
                // The checkbox takes care of taps on itself.
                if (event.target === event.currentTarget && !disabled) {
                  this._toggle(item);
                }
              }}
            >
              <ha-checkbox
                .checked=${live(item.completed !== this._toggling.has(item.uid))}
                .disabled=${disabled}
                .accessibleLabel=${item.summary}
                @change=${() => this._toggle(item)}
              ></ha-checkbox>
            </div>
            <span>${item.summary}</span>
          </li>
        `,
      )}
    </ul>`;
  }

  /** Check an item off, or bring it back. */
  private async _toggle(item: Item): Promise<void> {
    if (this._toggling.has(item.uid)) return;
    this._toggling = new Set(this._toggling).add(item.uid);
    try {
      await this._callTodo("update_item", {
        item: item.uid,
        status: item.completed ? "needs_action" : "completed",
      });
    } finally {
      const toggling = new Set(this._toggling);
      toggling.delete(item.uid);
      this._toggling = toggling;
    }
  }

  private async _clear(): Promise<void> {
    const helpers = await window.loadCardHelpers();
    const confirmed = await helpers.showConfirmationDialog(this, {
      title: this._texts.clear_question,
      text: this._texts.clear_explanation,
      confirmText: this._texts.clear,
      dismissText: this._texts.cancel,
      destructive: true,
    });
    if (confirmed) await this._callTodo("remove_completed_items");
  }

  private async _callTodo(action: string, data: object = {}): Promise<void> {
    try {
      await this.hass!.callService("todo", action, data, {
        entity_id: this._config!.entity,
      });
    } catch {
      // Home Assistant has already shown what went wrong.
    }
  }

  private _supports(feature: number): boolean {
    const list = this.hass?.states[this._config!.entity];
    return !!((list?.attributes.supported_features ?? 0) & feature);
  }

  private get _texts() {
    return textsIn(this.hass?.language);
  }

  static styles = css`
    ha-card {
      padding-block: var(--ha-space-2, 8px);
    }

    h2,
    summary {
      color: var(--secondary-text-color);
      font-size: var(--ha-font-size-m, 14px);
      font-weight: var(--ha-font-weight-medium, 500);
    }

    h2 {
      margin: 0;
      padding: var(--ha-space-3, 12px) var(--ha-space-4, 16px) 0;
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
      padding-inline-end: var(--ha-space-4, 16px);
    }

    li span {
      flex: 1;
      overflow-wrap: anywhere;
      padding-block: var(--ha-space-2, 8px);
    }

    .check {
      align-items: center;
      align-self: stretch;
      cursor: pointer;
      display: flex;
      flex: none;
      justify-content: center;
      min-height: 48px;
      width: 56px;
    }

    summary {
      align-items: center;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      list-style: none;
      min-height: 48px;
      padding-inline: var(--ha-space-4, 16px);
    }

    summary::-webkit-details-marker {
      display: none;
    }

    details[open] summary ha-svg-icon {
      transform: rotate(180deg);
    }

    details li span {
      color: var(--secondary-text-color);
      text-decoration: line-through;
    }

    .clear {
      margin-inline: var(--ha-space-2, 8px);
    }
  `;
}
