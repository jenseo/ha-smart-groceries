<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/custom_components/smart_groceries/brand/icon.png" alt="" width="96" align="right">

# Smart Groceries for Home Assistant

Sort the shopping list you already have in Home Assistant in the order you walk
through the store.

## What it does

Choose your store, tap sort, and your list follows your route through the store.

- **Keeps your list.** Works with your existing Home Assistant to-do list.
  Remove the integration and your list is still there.
- **One order per store.** You decide which sections a store has and in which
  order you pass them.
- **Learns from you.** Drag an item to the right section, or choose **Move to**
  in its menu, and it is remembered for that store.
- **Understands spellings.** "Tomato" and "tomatoes" can count as the same item.
- **No duplicates.** Milk is not added twice. With another amount, the card
  asks first. Checked-off items are kept once each, to uncheck when you plan.
- **A card made for the store.** Items by section, check off with one hand,
  switch store, add, rename and delete.
- **English and Swedish.** It follows the language of each person.

<table>
  <tr>
    <th>Switch store</th>
    <th>Drag to teach it</th>
  </tr>
  <tr>
    <td><img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/switch-store.gif" alt="Switching the card from Corner Shop to Market reorders the sections" width="260"></td>
    <td><img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/teach.gif" alt="Dragging avocados from Other to Fruit and vegetables, which is remembered for the store" width="260"></td>
  </tr>
  <tr>
    <th>Add an item</th>
    <th>No duplicates</th>
  </tr>
  <tr>
    <td><img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/add.gif" alt="Adding salmon, which lands under Meat and fish" width="260"></td>
    <td><img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/duplicates.gif" alt="Adding milk again is refused, and another amount asks whether to replace it" width="260"></td>
  </tr>
</table>

## Install

Requires Home Assistant 2026.12.2 or later.

1. Go to **Settings > Marketplace**, and select **Add from link** in the
   upper-right corner.
2. Enter `jenseo/ha-smart-groceries` and select **Add**. Choose **Integration**
   as the type if you are asked.
3. Open Smart Groceries in the list and select **Install**.
4. Go to **Settings > Devices & services**, select **Add integration**, and
   choose Smart Groceries.

### Updating

Updates are shown at the top of **Settings**. Restart Home Assistant after an
update, otherwise the old version keeps running. A repair under
**Settings > System > Repairs** reminds you and can restart for you.

## Set up

### Add a store

1. Go to **Settings > Devices & services > Smart Groceries** and select
   **Add store**.
2. If you already have a store, choose whether to start from common sections
   or from that store.
3. Name the store, and put the sections in the order you walk through it.
   Rename, reorder and remove as you like. Items whose section is not known go
   last, under "Other".

Stores are shared by all your lists, so any to-do list can be sorted for any
store. Select a store to edit it later.

<table>
  <tr>
    <th>Add a store</th>
    <th>Change the order</th>
  </tr>
  <tr>
    <td><img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/add-store.gif" alt="Adding a store named Supermarket, moving Dairy first and removing Pantry" width="260"></td>
    <td><img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/section-order.gif" alt="Moving Bakery first in Corner Shop, and the card following the new order" width="260"></td>
  </tr>
</table>

### Add the card

1. Open a dashboard, select the pencil to edit it, and select **Add card**.
2. Choose **Smart Groceries** and pick your list.

Or in YAML:

```yaml
type: custom:smart-groceries-card
entity: todo.shopping_list
```

The card is installed with the integration, so there is nothing else to add.
In the card, choose the store at the top. When the list is not in order, a sort
button is shown. Drag an item to another section, or use **Move to** in its
menu. On a touch screen, press and hold the item first.

### Actions

For automations and scripts: `smart_groceries.sort`, `add_item`,
`correct_section`, `link_spelling`, `unlink_spelling` and `suggest_sections`.
They are described under **Actions** in the developer tools.

## Do I need AI?

No. AI is optional and only saves you some work in the beginning.

Without AI, new items start under "Other". Move an item to the right section
once, and it is sorted automatically in that store from then on.

| | Without AI | With AI |
| --- | --- | --- |
| Items you have placed before | Sorted automatically | Sorted automatically |
| New items | You place them once | AI suggests a section |
| Capitals, spaces, hyphens and amounts | Handled | Handled |
| Different spellings, such as tomato and tomatoes | You link them once | AI recognises those that look alike, for sorting |

With AI, you use any provider you have connected to Home Assistant through
[AI Task](https://www.home-assistant.io/integrations/ai_task/), such as Anthropic,
OpenAI, Google or a local Ollama. To turn it on:

1. Add the provider's integration in Home Assistant, and an AI Task to it.
2. Open Smart Groceries, choose **Configure**, and choose that AI Task.

The AI is only asked when someone presses **Suggest sections** in the card, or
uses the `smart_groceries.suggest_sections` action. The button is only shown
while the list has products that the store does not know and that the AI has not
been asked about. The answers are remembered, so each product is normally only
asked about once per store.

The provider is sent the store's name, its sections, and the text of the items
with those products. The AI only chooses among the store's sections. It never
changes your list, and your own choices always win over the AI's.

## Credits

Started from
[integration_blueprint](https://github.com/ludeeus/integration_blueprint) (MIT).
