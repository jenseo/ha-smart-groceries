<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/custom_components/smart_groceries/brand/icon.png" alt="" width="96" align="right">

# Smart Groceries for Home Assistant

Sort the shopping list you already have in Home Assistant in the order you walk
through the store.

As a shopping list, the to-do lists in Home Assistant can be quirky: duplicates
pile up, and sorting by hand is fiddly. With Smart Groceries you add products
freely, they are sorted for you, and it learns where things go along the way.
Items are shown under the store's sections, such as Dairy or Bakery, so the
list is also quicker to scan.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/add.gif" alt="Adding salmon and apples, which land under Meat and fish and Fruit and vegetables, then typing mo and tapping mozzarella, checked off before, which comes back under Dairy" width="280">

## What it does

- **Sorted for the store you're in.** You decide which sections a store has and
  in which order you pass them, and the list follows. Switch store, and it
  follows that one. Items added by voice are put in their place too.
- **Learns from you.** Drag an item to the right section, or choose **Move to**
  in its menu, and it is remembered for that store. Next time it goes straight
  there.
- **AI if you want it.** Press **Sort with AI**, and an AI you have
  connected to Home Assistant places the items the store does not know yet.
  It is only asked when you press the button.
- **No duplicates.** Milk is not added twice, and duplicates that come in
  another way, such as by voice, are cleaned up. Checked-off items are kept once
  each, to uncheck when you plan.
- **Understands spellings.** "Tomato" and "tomatoes" can count as the same item.
- **A card made for the store.** Items by section, check off with one hand,
  switch store, add, rename, delete and write notes. Collapse the sections you are done
  with or saving for later. While you type, it offers what you checked off
  before, so common items take a tap.
- **Works where reception is poor.** Check items off without a connection while the
  card is open. They are sent when the connection is back,
  within 12 hours.
- **Your list stays where it is.** Your items stay in your to-do list in Home
  Assistant, and Smart Groceries keeps no copy. Adding by voice, from
  automations or from the to-do dashboard still works, and if you remove the
  integration, your list is still there.
- **Runs in your Home Assistant.** No account, no subscription and no cloud
  service of its own. It sends nothing out of your home unless you turn on AI.
- **In eight languages:** English, Dutch, French, German, Italian, Polish, Spanish
  and Swedish. It follows the language of each person.
  Would you like it in your language? Help with translating is welcome, see
  [Contributing](CONTRIBUTING.md#translations).

During the week, say "add milk to the shopping list" to Assist. In the store,
open the card: milk is already under Dairy, in the order you walk through the
store.

It works with any to-do list in Home Assistant, and fully with Local To-do,
Shopping List, Google Tasks and Mealie. See
[which to-do lists work](#which-to-do-lists-work).

## Install

Requires Home Assistant 2026.12.2 or later.

[![Open Smart Groceries in the Marketplace of your Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=jenseo&repository=ha-smart-groceries)

1. Press the button above, or search for Smart Groceries in
   **Settings > Marketplace**. Then select **Install**.
2. Go to **Settings > Devices & services**, select **Add integration**, and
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
   Rename, reorder and remove as you like. Common groceries are placed in the
   suggested sections, as long as you keep their names. Items whose section is
   not known go under "Other", after the store's own sections.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/add-store.gif" alt="Adding a store named Supermarket, moving Dairy first and removing Pantry" width="280">

Stores are shared by all your lists, so any to-do list can be sorted for any
store. Select a store to change its name or sections later. Administrators
get there from **Edit stores** in the card's store menu. The card follows the
new order at once.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/section-order.gif" alt="Moving Bakery first in Corner Shop, and the card following the new order" width="280">

### Add the card

1. Open a dashboard, select the pencil to edit it, and select **Add card**.
2. Choose **Smart Groceries** and pick your list.

Or in YAML:

```yaml
type: custom:smart-groceries-card
entity: todo.shopping_list
```

The card is installed with the integration, so there is nothing else to add.

## Using the card

Choose the store at the top, and the items follow its sections. The list itself
is kept in the same order, if your to-do list can be reordered. Items added in
another way, such as by voice, are moved to their place after a few seconds. If
you drag items in Home Assistant's own to-do list, your order is kept until the
list is sorted again, such as when someone adds or moves an item in the card.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/switch-store.gif" alt="Switching the card from Corner Shop to Market reorders the sections" width="280">

### Collapse sections

Tap a section's heading to collapse it, and tap it again to open it. A
collapsed section shows how many items it hides, so nothing is forgotten. It
stays collapsed in that browser, for that list and store.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/collapse.gif" alt="Tapping Fruit and vegetables and Bakery collapses them, showing 2 and 1 items hidden, then tapping Fruit and vegetables opens it again" width="280">

### Teach it where things go

Drag an item to another section, or use **Move to** in its menu. On a touch
screen, press and hold the item first. While you drag, the list folds to its
headings, and the section the item would land in is outlined, with its name
above the item. It is remembered for that store, and **Undo** puts it back.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/teach.gif" alt="Dragging dragon fruit from Other to Fruit and vegetables, which is remembered for the store" width="280">

If the store is missing a section, choose **New section…** last in **Move to**.
It is added last in the store, before "Other", and the item goes there.

To reorder the sections, or add one without an item, choose **Edit sections** in
the store menu. Press and hold a heading to drag it to its place, and select
**Done** when you are finished. Removing and renaming sections are in the setup
screens.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/edit-sections.gif" alt="Choosing Edit sections in the store menu and dragging Dairy up, while the other sections make room" width="280">

### What a store does not sell

Move an item to **Not in this store** when you have to buy it somewhere else.
It is remembered for that store. In your other stores, the item is in its usual
section.

Every store has this section, last on the list. It is collapsed each time you
open the card, and shows how many items are in it, so nothing is forgotten.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/not-in-this-store.gif" alt="Choosing Move to and Not in this store in the menu for frozen peas, which then go to that section, last and collapsed, showing 1 item" width="280">

### Add items

Type in the field at the top. An item the store knows goes straight to its
section.

While you type, items you checked off before are offered under the field, as
you wrote them. Tap one to put it back on the list.

The same item is not added twice. With another amount, or if the one on the list
has a [note](#notes), the card asks whether to replace
it or add the new one too. **Replace** also clears the note. An item you checked
off before gets its note back if you tap it, but not if you type it again.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/duplicates.gif" alt="Adding milk again is refused, and another amount asks whether to replace it" width="280">

To add several items at once, such as the ingredients of a recipe, paste them in
the same field. Each line becomes an item, without bullets, checkboxes and
headings that end with a colon. The card shows them first, with what is already
on the list, so that you can untick those you do not need. Up to 50 lines can be
added at a time.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/paste.gif" alt="Pasting five ingredients, unticking milk, which is on the list already, and adding the rest" width="280">

After you add several items at once, **Undo** takes all of them back.

Duplicates that come in another way, such as by voice or from Home Assistant's
own to-do list, are removed when nothing is lost: the same item with the same
amount and note twice, extra checked-off copies of a product (the last one
checked off stays), and a checked-off item of a product that is already on the
list. Two items with different amounts or notes are kept, since that is what
**Add too** makes.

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

An item's note, its description in Home Assistant, is shown under its name, with
at most two lines. Choose **Add note** or **Edit note** in the item's menu, if
your to-do list supports descriptions. Save it empty to remove it. Web addresses
in the note can be opened from **Edit note**.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/notes.gif" alt="Choosing Add note in the menu for bananas and writing ripe, for baking, which is then shown under the item" width="280">

Notes are never sent to an AI.

## Which to-do lists work

Smart Groceries works on any to-do list in Home Assistant, but some list
integrations support less than others. Sorting needs a list that can be
reordered. On the other lists, the card still shows items by section, but the
list itself keeps its order. Removing duplicates needs a list that items can be
removed from.

Changes made in Home Assistant show up right away, whichever list you use.
Changes made in the list's own app, such as adding milk in Bring!, show up in
Home Assistant the next time it checks the list. Smart Groceries removes
duplicates and moves new items to their place when they do, and the card shows
them in their sections.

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

Rows that are not tested yet come from what each integration says it supports.
Items can be added and checked off on all of them, with two exceptions.
Cookidoo's shopping list holds the ingredients of its recipes, so items can't
be added there, only to Additional purchases.
Picnic's list is the shopping cart, which items can only be added to, so they
can't be checked off either. Grocy has no to-do list in Home Assistant, so it
can't be used.

¹ Can be changed in the AnyList integration's options.

² Sorting a long list can be slow, since the Mealie integration saves the whole
list again for each item that moves. In a test, 10 shuffled items took a second
and 40 took 18 seconds. Once the list is sorted, few items need to move.
This is [reported to Home Assistant](https://github.com/home-assistant/core/issues/200539).

Mealie can also shorten what you add, such as "minced beef" to "beef". To keep
items as written, turn off "Recognize food in new items" in the Mealie
integration's options.

Help is welcome here. If you use one of the lists that is not tested yet, or
another one, please tell how it went: whether sorting, adding, removing
duplicates and checking off work, and how long changes take to show up.
[Open an issue](https://github.com/jenseo/ha-smart-groceries/issues/new), or a
pull request that updates the table.

## Actions

For automations and scripts: `smart_groceries.sort`, `add_item`,
`correct_section`, `link_spelling`, `unlink_spelling` and `suggest_sections`.
They are described under **Actions** in the developer tools.

## Suggesting sections with AI (optional)

AI is optional and only saves you some work in the beginning.

Common groceries, such as milk and tomatoes, are known from the start in all
languages that Smart Groceries is in. This works in sections that still have the name they were
suggested with, such as "Dairy".

Without AI, other new items start under "Other". Move an item to the right section
once, and it is sorted automatically in that store from then on.

| | Without AI | With AI |
| ------------------------------ | --- | --- |
| Items you have placed before | Sorted automatically | Sorted automatically |
| Common groceries | Sorted automatically | Sorted automatically |
| Other new items | You place them once | AI suggests a section |
| Capitals, spaces, hyphens and amounts | Handled | Handled |
| Different spellings, such as tomato and tomatoes | You link them once | AI recognises those that look alike, for sorting |

With AI, you use any provider you have connected to Home Assistant through
[AI Task](https://www.home-assistant.io/integrations/ai_task/), such as Anthropic,
OpenAI, Google or a local Ollama. To turn it on:

1. Add the provider's integration in Home Assistant, and an AI Task to it.
2. Open Smart Groceries, choose **Configure**, and choose that AI Task.

The AI is only asked when someone presses **Sort with AI** in the card, or
uses the `smart_groceries.suggest_sections` action. The button is only shown
while the list has products that the store does not know and that the AI has not
been asked about. The answers are remembered, so each product is normally only
asked about once per store.

<img src="https://raw.githubusercontent.com/jenseo/ha-smart-groceries/main/docs/images/ai.gif" alt="Bananas and milk are in their sections from the start, and four items are under Other. After pressing Sort with AI, those move to their sections too" width="280">

The provider is sent the store's name, its sections, and the text of the items
with those products. The AI only chooses among the store's sections. It never
changes your list, and your own choices always win over the AI's.

## Enjoying Smart Groceries?

Please consider giving it a ⭐ on
[GitHub](https://github.com/jenseo/ha-smart-groceries) to help others find it!

## Credits

Started from
[integration_blueprint](https://github.com/ludeeus/integration_blueprint) (MIT).
