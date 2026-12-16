# Design

Sort the to-do list you already have in the order you walk through a store.

## Decisions

- **Works with existing lists.** We never create our own list or copy items. Removing the integration leaves the list intact.
- **Only sorting and what supports it.** No prices, offers or store lookups.
- **AI is optional** and goes through Home Assistant's AI Task, so any provider works. Without one, sections are learned from the user's corrections.
- **The AI only picks a section from the store's own list.** It never edits, adds or removes items. Anything unknown goes last, under "Other". If the AI fails, the list is left untouched.
- **Corrections always beat the AI.** They are remembered per store and survive restarts and renamed sections. AI answers are remembered too, so each item is normally only asked about once per store.
- **Names are matched through an index** shared by all stores. Cleanup (case, spaces, hyphens, stray question marks) is automatic. Other spellings come from the AI or the user.
- **Never merge on spelling similarity alone.** In Swedish, "mjöl" (flour) and "mjölk" (milk) are closer than "tomat" and "tomater".
- **Sorting may use AI guesses about names. Duplicate handling may not:** only exact matches after cleanup, or pairs the user approved.
- **The user's text is never rewritten.** "grädde 2 x 5 dl" keeps its amount but is recognised as "grädde".
- **Automatic removal of duplicates is off by default.** Count purchase history before removing anything.
- **Code, comments and docs are in English.** English and Swedish translations ship from the start.

## How it behaves

**Stores**

- Stores are [shared by all lists](adr/0001-stores-are-shared-by-all-lists.md). Any to-do list works without being set up.
- A new store starts with common sections, in the user's language, to rename, reorder and remove.
- Two stores cannot have the same name.
- Removing a section forgets its corrections, so its products go to "Other". Removing a store forgets all its corrections.

**Sorting**

- Items are in section order, then alphabetical by product, also under "Other". The same product always ends up together.
- Each list remembers its current store. Without a store given, sorting uses that one.
- A list is sorted when asked to, when its store is switched, and when an item is added through Smart Groceries. Never because of other changes, so it does not move while someone is arranging it.

**Names and corrections**

- Clear amounts are ignored: a separate number first, or last with a unit or an "x". "milk 2 l", "milk x2", "2 milk" and "cream 2 x 5 dl" have one. "7up", "3-grain bread" and "omega 3" do not. A last number alone is kept, so that "omega 3" and "omega 6" are different products. The price is that "milk 2" is not recognised as milk.
- Links between spellings apply in all stores and can be undone. The product linked to keeps its sections. In stores where it has none, the linked spelling's section is used for both. A new link never moves a product that already has a section, also if it got it through an earlier link.
- After undoing a link, each spelling has the sections it had before, except where a section was chosen while they were linked. Both keep that one. Removing the section they share forgets the sections of both in that store.
- A correction to "Other" is remembered like any other, so AI is not asked about it.

**Adding**

- The same product with the same amount, or both without one, is not added again, and the list is not sorted.
- Amounts are the same if only their form differs: "milk 2 l" and "2L milk", or "2 milk" and "milk x2". Units are not converted or translated, so "1 l" and "10 dl" are different. When in doubt, the item is added.
- The answer says whether the item was added, and lists what was already left to buy of the same product, whatever the amount.
- Without a current store, or if the list cannot be sorted, the item is just added. If sorting fails, the item is still added and the answer says so.
- The same product with a different amount is added beside the first. The card can ask: Replace, Keep or Add both.
- An item is only ever replaced after the user said yes in the card. Actions cannot replace.
- Checked-off items do not count as duplicates.
- Items added by voice or in Home Assistant's own list view bypass Smart Groceries. They wait for the next sort, and duplicates for step 9.

## Words we use

See the [glossary](../GLOSSARY.md).

## Where we test

1. **Actions, in a test Home Assistant with a real local to-do list and a fake AI.** Sort, add, correct a section, link two names. Also after a reload. Catches most behaviour. Misses how good a real AI is.
2. **Setup screens.** Adding and editing stores and sections, including mistakes and recovery. Misses how the screens look.
3. **Name matching on its own.** Many spelling pairs, quickly. Misses whether the rest of the integration uses it correctly.
4. **The card's connection to the integration,** when we get to the card. The card needs its own browser tests and a try on a real phone.

Real AI answers are checked separately with a set of real item names, not in the automatic tests.

## Order of work

Everything up to step 6 works without AI.

1. Sort with known sections, unknown items last (done)
2. Stores and sections in the setup screens (done)
3. Name matching (done)
4. Corrections, remembered per store (done)
5. Adding without duplicates (done)
6. Card: sections, sorting, a menu for switching store, asking about duplicates, dragging between sections with "always put it here for this store?", and a "Move to" menu
7. AI for unknown items and spellings, with remembered answers
8. Frequently bought items, counted from history
9. Duplicate cleanup
10. Optional: choose the store from the zone you are in

Later ideas: copy what a store has learned to a new store, a built-in word list for common groceries, and sorting when items are added by voice.

Before sharing: short videos of sorting a list, dragging an item to teach it, and setting up a store.
