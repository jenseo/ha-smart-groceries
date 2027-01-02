<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/custom_components/smart_groceries/brand/icon.png" alt="" width="96" align="right">

# Smart Groceries for Home Assistant

Sort the shopping list you already have in Home Assistant in the order you walk
through the store.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/add.gif" alt="Adding salmon and apples, which land under Meat and fish and Fruit and vegetables, then typing mo and tapping mozzarella, checked off before, which comes back under Dairy" width="280">

## What it does

- **Follows your store.** Items are sorted by section, in the order you pass them.
- **Learns from you.** Move an item once, and it is remembered for that store.
- **AI if you want it.** One press finds sections for items the store does not
  know yet, which saves you moving them yourself. It is only asked when you press.
- **No duplicates.** Milk is not added twice, and "tomato" and "tomatoes" can
  count as the same item.
- **Meals.** Save what you buy for taco night, and add all of it at once.
- **Made for one hand in the store.** You can check items off also where reception
  is poor.
- **Your list stays where it is,** in Home Assistant, also if you remove Smart
  Groceries. Voice and automations work as before.
- **Private.** There is no account or cloud service, and nothing leaves your home
  unless you turn on AI.

It works with [any to-do list](#which-to-do-lists-work) in Home Assistant, and is
in English, Dutch, French, German, Italian, Polish, Spanish and Swedish.
[Help with translating](CONTRIBUTING.md#translations) is welcome.

## Install

Requires Home Assistant 2026.12.2 or later.

[![Open Smart Groceries in the Marketplace of your Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=jenseo&repository=ha-smart-groceries)

1. Press the button above, or search for Smart Groceries in
   **Settings > Marketplace**. Then select **Install**.
2. Go to **Settings > Devices & services**, select **Add integration**, and
   choose Smart Groceries.

After an update, restart Home Assistant. Otherwise the old version keeps running.
A repair under **Settings > System > Repairs** reminds you and can restart for you.

## Set up

### Add a store

1. Go to **Settings > Devices & services > Smart Groceries** and select
   **Add store**.
2. Name the store, and put its sections in the order you walk through it. Rename,
   reorder and remove as you like.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/add-store.gif" alt="Adding a store named Supermarket, moving Dairy first and removing Pantry" width="280">

<details>
<summary>More about stores</summary>

<br>

Stores are shared by all your lists, so any to-do list can be sorted for any
store.

If you already have a store, you can choose to start a new one from it instead
of from common sections.

Common groceries are placed in the suggested sections, as long as you keep their
names. Items whose section is not known go under "Other", after the store's own
sections.

To change a store later, select it in the same place. Administrators also get
there from **Edit stores** in the card's store menu. The card follows the new
order at once.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/section-order.gif" alt="Moving Bakery first in Corner Shop, and the card following the new order" width="280">

</details>

### Add the card

1. Open a dashboard, select the pencil to edit it, and select **Add card**.
2. Choose **Smart Groceries** and pick your list.

The card is installed with the integration, so there is nothing else to add.

<details>
<summary>Add it in YAML</summary>

<br>

```yaml
type: custom:smart-groceries-card
entity: todo.shopping_list
```

</details>

## Using the card

Choose the store at the top, and the items follow its sections.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/switch-store.gif" alt="Switching the card from Corner Shop to Market reorders the sections" width="280">

<details>
<summary>More about the order of the list</summary>

<br>

The list itself is kept in the same order as the card, if your to-do list can be
reordered. Items added in another way, such as by voice, are moved to their place
after a few seconds.

If you drag items in Home Assistant's own to-do list, your order is kept until the
list is sorted again, such as when someone adds or moves an item in the card.

</details>

### Teach it where things go

Drag an item to another section, or use **Move to** in its menu. On a touch
screen, press and hold the item first. It is remembered for that store, and **Undo**
puts it back.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/teach.gif" alt="Dragging dragon fruit from Other to Fruit and vegetables, which is remembered for the store" width="280">

<details>
<summary>More about sections</summary>

<br>

**Add a section.** Choose **New section…** last in **Move to**. It is added last
in the store, before "Other", and the item goes there.

**Reorder sections.** Choose **Edit sections** in the store menu. Press and hold a
heading to drag it to its place, and select **Done** when you are finished. You
can also add a section here. Removing and renaming sections are in the setup
screens.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/edit-sections.gif" alt="Choosing Edit sections in the store menu and dragging Dairy up, while the other sections make room" width="280">

**Collapse a section.** Tap its heading, and tap it again to open it. It shows how
many items it hides, and stays collapsed in that browser, for that list and store.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/collapse.gif" alt="Tapping Fruit and vegetables and Bakery collapses them, showing 2 and 1 items hidden, then tapping Fruit and vegetables opens it again" width="280">

</details>

### Suggesting sections with AI (optional)

Common groceries, such as milk and tomatoes, are known from the start. Other new
items start under "Other" until you move them once. With AI, you can press **Sort
with AI** to have those placed for you.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/ai.gif" alt="Bananas and milk are in their sections from the start, and four items are under Other. After pressing Sort with AI, those move to their sections too" width="280">

To turn it on:

1. Add an AI provider to Home Assistant, with an
   [AI Task](https://www.home-assistant.io/integrations/ai_task/). Anthropic,
   OpenAI, Google and a local Ollama are examples.
2. Open Smart Groceries, choose **Configure**, and choose that AI Task.

**What is sent:** the store's name, its sections, and the text of the items the
store does not know. The AI never changes your list, and your own choices always win
over the AI's.

<details>
<summary>More about AI</summary>

<br>

| | Without AI | With AI |
| ------------------------------ | --- | --- |
| Items you have placed before | Sorted automatically | Sorted automatically |
| Common groceries | Sorted automatically | Sorted automatically |
| Other new items | You place them once | AI suggests a section |
| Capitals, spaces, hyphens and amounts | Handled | Handled |
| Different spellings, such as tomato and tomatoes | You link them once | AI recognises those that look alike, for sorting |

Common groceries are known in all languages that Smart Groceries is in. This works
in sections that still have the name they were suggested with, such as "Dairy".

The AI is only asked when someone presses **Sort with AI**, or uses the
`smart_groceries.suggest_sections` action. The button is only shown while the list
has products that the store does not know and that the AI has not been asked about.
The answers are remembered, so each product is normally only asked about once per
store. The AI only chooses among the store's sections.

</details>

### What a store does not sell

Move an item to **Not in this store** when you have to buy it somewhere else. In
your other stores, it is still in its usual section.

<details>
<summary>More about Not in this store</summary>

<br>

Every store has this section, last on the list. It is collapsed each time you open
the card, and shows how many items are in it, so nothing is forgotten.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/not-in-this-store.gif" alt="Choosing Move to and Not in this store in the menu for frozen peas, which then go to that section, last and collapsed, showing 1 item" width="280">

</details>

### Add items

Type in the field at the top. An item the store knows goes straight to its
section. While you type, items you checked off before are offered, so common items
take a tap.

To add several items at once, such as the ingredients of a recipe, paste them in
the same field. Untick those you do not need, and add the rest.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/paste.gif" alt="Pasting five ingredients, unticking milk, which is on the list already, and adding the rest" width="280">

<details>
<summary>More about adding items</summary>

<br>

When you paste, each line becomes an item, without bullets, checkboxes and headings
that end with a colon. Up to 50 lines can be added at a time. **Undo** takes all of
them back.

An item you checked off before gets its [note](#notes) back if you tap it, but not
if you type it again.

</details>

<details>
<summary>More about duplicates</summary>

<br>

The same item is not added twice. With another amount, or if the one on the list
has a [note](#notes), the card asks whether to replace it or add the new one too.
**Replace** also clears the note.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/duplicates.gif" alt="Adding milk again is refused, and another amount asks whether to replace it" width="280">

Duplicates that come in another way, such as by voice or from Home Assistant's own
to-do list, are removed when nothing is lost:

- the same item with the same amount and note twice
- extra checked-off copies of a product, where the last one checked off stays
- a checked-off item of a product that is already on the list

Two items with different amounts or notes are kept, since that is what **Add too**
makes.

Two spellings of the same product can be linked with **Same as** in an item's menu.

</details>

### Meals

Save what you usually buy for a meal, and add all of it at once. Press the fork and
knife at the top of the card, then **New meal**, and type or paste its items.

To add meals, tick one or several and press **Add…**. Untick what you already have
at home, and add the rest.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/meal.gif" alt="Opening the meals, ticking Taco night, unticking the salsa and adding the rest" width="280">

<details>
<summary>More about meals</summary>

<br>

You can also start to type a meal's name in the field for adding items, and choose
it there.

Meals are shared by all your lists. Anyone who can change the list can also make,
change and delete meals.

</details>

### Meals

Save what you usually buy for a meal, such as "Taco night", and add all of it to
the list at once. Press the fork and knife at the top of the card, then **New
meal**. Give it a name, and type or paste its items.

To add meals, tick one or several, such as those for this week, and press
**Add…**. The card shows their items first, so that you can untick what you
already have at home. You can also start to type a meal's name in the field for
adding items, and choose it there.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/meal.gif" alt="Opening the meals, ticking Taco night, unticking the salsa and adding the rest" width="280">

Meals are shared by all your lists. Anyone who can change the list can also make,
change and delete meals.

### Notes

Choose **Add note** in an item's menu, for things like "ripe, for baking". It is
shown under the item, and is never sent to an AI.

<details>
<summary>More about notes</summary>

<br>

A note is the item's description in Home Assistant, so your to-do list has to
support those. At most two lines are shown.

Choose **Edit note** to change it, or to open web addresses in it. Save it empty to
remove it.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/notes.gif" alt="Choosing Add note in the menu for bananas and writing ripe, for baking, which is then shown under the item" width="280">

</details>

### Without a connection

You can check items off while reception is poor, as long as the card is already
open. They are sent when the connection is back, within 12 hours.

## Which to-do lists work

Any to-do list in Home Assistant works, and the card always shows items by section.
Keeping the list itself sorted needs one that can be reordered.

| To-do list                     | Sorting | Removes duplicates | Changes from its own app | Tested  |
| ------------------------------ | ------- | ------------------ | ------------------------ | ------- |
| Local To-do                    | Yes     | Yes                | (no app)                 | Yes     |
| Shopping List                  | Yes     | Yes                | (no app)                 | Yes     |
| Google Tasks                   | Yes     | Yes                | Within 30 minutes        | Not yet |
| Mealie                         | Yes²    | Yes                | Within 5 minutes         | Yes     |
| Todoist                        | No      | Yes                | Within a minute          | Not yet |
| Bring!                         | No      | Yes                | Within 90 seconds        | Not yet |
| OurGroceries                   | No      | Yes                | Within a minute          | Not yet |
| Cookidoo, Additional purchases | No      | Yes                | Within 90 seconds        | Not yet |
| Cookidoo, Shopping list        | No      | No                 | Within 90 seconds        | Not yet |
| CalDAV                         | No      | Yes                | Within 15 minutes        | Not yet |
| AnyList (from HACS)            | No      | Yes                | Within 30 minutes¹       | Not yet |
| Picnic                         | No      | No                 | Within 30 minutes        | Not yet |

¹ Can be changed in the AnyList integration's options.

² Can be slow with long lists, see below.

Do you use a list that is not tested yet, or another one? Please
[tell how it went](https://github.com/jenseo/ha-smart-groceries/issues/new).

<details>
<summary>More about to-do lists</summary>

<br>

**Not tested yet.** Those rows come from what each integration says it supports. It
helps to know whether sorting, adding, removing duplicates and checking off work,
and how long changes take to show up. A pull request that updates the table is
welcome too.

**Changes from the list's own app,** such as adding milk in Bring!, show up in Home
Assistant the next time it checks the list. Smart Groceries then removes duplicates
and moves new items to their place. Changes made in Home Assistant show up right
away.

**Removing duplicates** needs a list that items can be removed from.

**Adding and checking off** work on all of them, with two exceptions. Cookidoo's
shopping list holds the ingredients of its recipes, so items can only be added to
Additional purchases. Picnic's list is the shopping cart, which items can only be
added to, so they can't be checked off.

**Grocy** has no to-do list in Home Assistant, so it can't be used.

**Mealie** can be slow to sort, since its integration saves the whole list again for
each item that moves. In a test, 10 shuffled items took a second and 40 took 18
seconds. Once the list is sorted, few items need to move. This is
[reported to Home Assistant](https://github.com/home-assistant/core/issues/200539).

Mealie can also shorten what you add, such as "minced beef" to "beef". To keep items
as written, turn off "Recognize food in new items" in the Mealie integration's
options.

</details>

## Actions

For automations and scripts: `smart_groceries.sort`, `add_item`,
`correct_section`, `link_spelling`, `unlink_spelling` and `suggest_sections`.
They are described under **Actions** in the developer tools.

## Enjoying Smart Groceries?

Please consider giving it a ⭐ on
[GitHub](https://github.com/jenseo/ha-smart-groceries) to help others find it!

## Credits

Started from
[integration_blueprint](https://github.com/ludeeus/integration_blueprint) (MIT).
