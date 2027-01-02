# Design

Sort the to-do list you already have in the order you walk through a store.

## Decisions

- **Works with existing lists.** We never create our own list or copy items. Removing the integration leaves the list intact.
- **Only sorting and what supports it.** No prices, offers or store lookups.
- **AI is optional** and goes through Home Assistant's AI Task, so any provider works. Without one, sections are learned from the user's corrections, and common products are known from the start.
- **Common products are known from the start,** from a word list for each language that is installed with the integration. Nothing is asked for over the network.
- **The AI is only asked when the user asks for it,** with a button in the card or an action, so that nobody pays for calls they did not choose. The AI Task is chosen in Smart Groceries' options, and none is chosen at first.
- **The AI only picks a section from the store's own list.** It never edits, adds or removes items. Anything unknown goes under "Other", after the store's own sections. If the AI fails, the list is left untouched.
- **Corrections always beat the AI.** They are remembered per store and survive restarts and renamed sections. AI answers are remembered too, so each item is normally only asked about once per store.
- **Names are matched through an index** shared by all stores. Cleanup (case, spaces, hyphens, stray question marks, curly apostrophes, and acute, grave and circumflex accents on vowels) is automatic. Other spellings come from the AI or the user.
- **Never merge on spelling similarity alone.** In Swedish, "mjöl" (flour) and "mjölk" (milk) are closer than "tomat" and "tomater".
- **Sorting may use AI guesses about names. Duplicate handling may not:** only exact matches after cleanup, or pairs the user approved.
- **The user's text is never rewritten.** "grädde 2 x 5 dl" keeps its amount but is recognised as "grädde".
- **A product is on a list at most once,** unless the user added it again on purpose with a different amount or note. Checked-off items are the list's only history, with one per product, to uncheck when planning. Duplicates are only removed automatically when nothing is lost.
- **Code, comments and docs are in English.** Smart Groceries is also in Dutch, French, German, Italian, Polish, Spanish and Swedish.

## How it behaves

**Stores**

- Stores are [shared by all lists](adr/0001-stores-are-shared-by-all-lists.md). Any to-do list works without being set up.
- A new store starts with common sections to rename, reorder and remove. They are in the language of the person who adds it, or in English if there is no translation. Saved names are never translated.
- A new store can instead start from a store already set up. Its sections are copied in their order, to rename, reorder and remove as usual, and so is what that store knows about products: corrections and suggestions. Products follow a section that is renamed before saving, and those of a section that is removed are unknown. This is copied once, when the store is added. After that the stores are changed separately, since stores are refitted, and a correction in one never changes the other.
- Every store ends with "Other", for products whose section is not known, and then "Not in this store", for those that are known to be bought somewhere else. Neither can be renamed, moved or removed, so the card shows them in the language of each person.
- What is in "Not in this store" is a correction like any other, for that store only. Only people choose it: the AI is not offered it, since it cannot know what a store sells. A new store that starts from another does not copy it, since what one store lacks says little about the next.
- Before "Not in this store" was built in, people could add a section with that name. When updating, it becomes the built-in one, if the name is the same in any language and regardless of capitals, and its corrections move along. What the AI suggested for it is forgotten. The same goes for "Other", whose name in a new language can also have been used. Lists get the new order the next time they are sorted. A section with any other name is left as it is, since what it is for is not guessed.
- Two stores cannot have the same name.
- Stores are set up in the setup screens, by administrators. Sections can also be [added and reordered from the card](adr/0002-sections-are-added-and-reordered-in-the-card.md), by anyone who may change the list shown, since that is where a missing or misplaced section is noticed. Their names follow the same rules as in the setup screens: not empty, not repeated, and not "Other" or "Not in this store" in any language. Removing and renaming sections stay in the setup screens. If both change a store at once, the last save wins.
- Removing a section forgets its corrections, so its products go to "Other", or to where the word list for common products places them. Removing a store forgets all its corrections.

**Sorting**

- Items are in section order, then alphabetical by product, also under "Other". The same product always ends up together.
- The alphabetical order is that of the language the store was added in, since everyone shares the list.
- Each list remembers its current store. Without a store given, sorting uses that one. If there are several stores and none has been used for the list, actions ask for one.
- A list is sorted as a whole when asked to, when its store is switched, when an item is added through Smart Groceries, and when an item or a section is moved in the card. Other lists with the same store are left as they are then.
- It is also sorted when the order of its current store changes without any new item: when the store's sections are changed in the setup screens, and when a product's section is corrected with an action. Only lists used for shopping are, and not if the change makes no difference, such as a new name for the store.
- Items added some other way, such as by voice or in Home Assistant's own list view, are moved to their place for the current store, each to right after the item that comes before it in store order. Only new items are moved, so a sorted list stays sorted and an order made by hand is kept. An item is new if it was added, or unchecked so that it is left to buy again. This only happens on lists used for shopping, and the AI is never asked.
- New items are moved once nothing has been added, removed or checked off for five seconds, since several are often added in a row, and the list should not change under someone who is still typing. Duplicates are removed first, without waiting.
- What is new is not known after a restart, or when the list has been reloaded, so nothing is moved until the next change. If a move fails, it is logged and tried again after the next change, not before.
- Opening the card never sorts the list. It cannot be told then whether the order is outdated or made by hand, and looking at a list should not change it.

**Names and corrections**

- Clear amounts are ignored: a separate number first, or last with a unit or an "x". "milk 2 l", "milk x2", "2 milk" and "cream 2 x 5 dl" have one. "7up", "3-grain bread" and "omega 3" do not. A last number alone is kept, so that "omega 3" and "omega 6" are different products. The price is that "milk 2" is not recognised as milk.
- Units of all languages count at once, since lists can mix languages. Those that start names in another language, such as "Tube" in "1 Tube Senf" but "1 tube socks", only count first when Home Assistant is in their language. That is not the language of the store or the person, since products are shared by all of them.
- Small words between a unit and a product, such as "of" in "2 cans of tomatoes" and "de" in "1 kg de tomates", are part of the amount, in all languages at once. They only count right after a unit, so "2 pommes de terre" keeps its name. The price is that "2 packs De Cecco" is recognised as "Cecco".
- Cleanup ignores acute, grave and circumflex accents on vowels (é è ê, á à â, and so on), since in groceries they are mostly in loan words that people write in different ways: "crème", "créme" and "creme" are one product. Marks that make letters of their own are kept, so that "mal" and "mål", or "far" and "får", stay different. Like the rest of cleanup, this counts for both sorting and duplicates. What was saved under an accented spelling is found under the new one, and a link between two spellings that cleanup now makes the same is dropped.
- Links between spellings apply in all stores and can be undone. The product linked to keeps its sections. In stores where it has none, the linked spelling's section is used for both. A new link never moves a product that already has a section, also if it got it through an earlier link.
- After undoing a link, each spelling has the sections it had before, except where a section was chosen while they were linked. Both keep that one. Removing the section they share forgets the sections of both in that store.
- A correction to "Other" is remembered like any other, so AI is not asked about it.

**Common products**

- The word list has a few hundred products in each language, each with its suggested section, and its singular, plural and other common spellings. Only exact matches after cleanup count, as everywhere. Each product has a fixed key in English, so that the files are easy to translate.
- It only counts for sections that still have their suggested name, in the language of the store and regardless of capitals. A section that was renamed can have become something else, so it gets no help, even if it was only from "Dairy" to "Dairy and eggs". Products whose suggested section the store does not have are unknown.
- Corrections count before it, and so does what the AI has already suggested in the store. The AI is not asked about products that the word list places. The price is that in a store with both "Dairy" and an added "Cheese", cheese is in "Dairy" until someone moves it.
- It is looked up when needed and never saved with the store, so it also helps stores that are already set up, and additions to it help all of them.
- It only says which section a product is in. It never says that two spellings are the same product, so it does not count for duplicates.

**Suggestions**

- The AI is asked about products left to buy that the store knows nothing about: no correction, no suggestion and no common product for any spelling. At most 50 at a time.
- It is told the store's name, its sections and "Other" in the store's language, and the text of the first item of each product. Notes are never sent, since they can be personal. It can only answer with one of those sections.
- An answer of "Other" is remembered like any other, so the product is not asked about again in that store. Answers that are missing or not a section of the store count as "Other".
- Corrections of any spelling count before suggestions of any spelling.
- Each product asked about is also offered up to five products that look like it, as the short form they are saved in ("wholemilk"): products with a correction in any store, and products on the list, so that new spellings of new products are found too. Not products that are a suggested spelling themselves, nor products the user said it is not. The AI may answer that the item is one of them. It is told that the correct spelling is the product, so that "tomatos" is said to be "tomato" and not the other way round. A misspelling that has a correction is therefore not found from its correct spelling. If it says that one spelling is another that it also says is a third, both are the third. Spellings that lead back to themselves are left out. Looking alike only decides what is offered, never what is the same, so "courgette" and "zucchini" stay two products, each with its section.
- A suggested spelling applies in all stores, but only to sorting, never to duplicates. In a store where the product it points to has a correction, that correction counts before the suggestion. Elsewhere the spelling is unknown and can be asked about. Links count before it, and undoing a link also undoes a suggested spelling.
- The card asks about each suggested spelling of an item left to buy, one at a time: "Is tomatos the same as tomato?" "Same" links them, so they count for duplicates too. "Not the same" undoes the suggested spelling. Undoing a link or a suggested spelling, in any way, is remembered, so the AI is not offered that product for that spelling again, until the user links them.
- Removing a section forgets what was suggested for it, so its products can be asked about again.
- If the AI fails or answers in the wrong form, nothing is remembered, the list is left as it is, and the user is told. Otherwise the list is sorted, if it can be.

**Adding**

- The same product with the same amount and note, or both without, is not added again, and the list is not sorted.
- A note is an item's description, such as "lactose-free". Notes are compared as they are written, apart from spaces around them, and an empty one is no note. A note on only one of two items is a difference, since both kinds should probably be bought.
- Amounts are the same if only their form differs: "milk 2 l" and "2L milk", or "2 milk" and "milk x2". Units are not converted or translated, so "1 l" and "10 dl" are different. When in doubt, the item is added.
- The answer says whether the item was added, and lists what was already left to buy of the same product, whatever the amount.
- Without a current store, or if the list cannot be sorted, the item is just added. If sorting fails, the item is still added and the answer says so.
- The same product with a different amount or note is added beside the first. The card asks first, see below.
- An item is only ever replaced after the user said yes in the card. Actions cannot replace. The item becomes what was typed, so its old note is cleared, unless only the list's own app can change notes.
- Adding a product that is checked off unchecks that item, with the text just typed. Its note only comes back if the user picked that item, by unchecking it or among those offered while typing, since a note such as "for Saturday" may be about last time, or if only the list's own app can change notes. A product is never both left to buy and checked off.
- Several items can be added at once, at most 100. Each is added as above, those with another amount or note beside what is there, and the list is sorted once, after the last. Adding stops at the first item that fails, since the rest probably would too, and each can take long to fail on a list that is kept somewhere else. What was added before it stays, and the answer says how far it got. What is on the list already can be asked for first, without changing anything.
- If the same amount is on the list already, it can be bought once more when several items are added. The item on the list is then changed, such as "Minced meat 500 g" to "Minced meat 2 x 500 g", and Undo changes it back. If it is no longer left to buy when the items are added, the new one is added as it is.
- An amount is bought several times by putting a number before it, as in "2 x 500 g", and not by adding it up, since that is how it is sold. A number alone, or of packs, is counted up: "2 avocados" twice is "4 avocados".
- Adding several items can be undone as a whole: new items are removed, and those that were checked off are again, with their text and note from before. What someone checked off or removed meanwhile is left as it is. It is not offered if the list cannot remove items, or does not show at once what was added.
- Items added by voice or in Home Assistant's own list view bypass Smart Groceries. They are moved to their place soon after, and duplicates are removed.

**Meals**

- A meal is a name and the items to buy, as they were written, at most 50. It is not a recipe, so it has no instructions, portions or pictures, and no day.
- Meals are shared by all lists, as stores are. Anyone who may change the list shown can make, change and delete them, also those who are not administrators.
- Two meals cannot have the same name, regardless of capitals.
- When several meals are added together, the same amount of a product is bought for each that needs it. Without an amount, one is enough, such as for salt. Different amounts stay separate items. What is there twice in the same meal, or in pasted lines, is not combined, since it is probably the same thing. Pasted lines count as one meal beside the others.
- Deleting a meal leaves what was added from it on the lists. It can be undone right after.
- Pasted lines cannot be saved as a meal where they are shown. The checkboxes there say what to buy this time, and it would not be clear whether an unticked item is part of the meal.

**Checked off and duplicates**

- Checking an item off removes an older checked-off item of the same product. The one checked off last stays, written as it was. Notes can be lost here, as amounts are, since it is only history.
- Unchecking an item whose product is left to buy works like adding: with the same amount and note the checked-off item is removed, since the product is already there. With a different amount or note the card asks first, as when adding.
- On lists used for shopping, duplicates that bypass Smart Groceries are removed automatically when nothing is lost: extra checked-off items of a product (the one checked off last stays), the same amount and note left to buy twice, and a checked-off item of a product that is left to buy. Two items left to buy with different amounts or notes are left alone, since that is what "Add too" makes.
- A list is used for shopping once Smart Groceries has sorted it, been used to add to it (also if the user then cancels), or had a store chosen for it in the card. This is remembered. Other to-do lists, such as chores, are never touched. Showing a list in the card is not enough, since anyone who may see it can do that.
- Duplicates are found when the list changes, never by asking the AI.
- Lists that cannot delete items keep their duplicates.
- Delete removes an item in either state, and nothing about it is kept.

**The card**

- Replaces Home Assistant's own to-do card for shopping. Shows one list, chosen in the card's settings, without due dates. Designed first for one hand on a phone in the store.
- Uses Home Assistant's own components, icons and theme colours, and none of its own but the logo, so that it works with any theme. Those components may change, so a Home Assistant update can require a fix.
- The logo is the icon beside the store's name, where it takes no room from the list. It has its own colours there, on a background of its own, so that it is recognised and works with any theme. When nothing is left to buy, its cart is shown larger, in the theme's colour, with the name Smart Groceries. The card says its name nowhere else, since people look at it many times a day.
- An item's note is shown under its name, in the smaller, secondary text of Home Assistant's own to-do card, also among the checked-off items. It has at most two lines, so that a long one does not push the list away, and is plain text, which is lighter than Markdown with long lists. Items without a note look as if there were none. Notes are also shown where the user chooses between items: when asked about adding, and among the checked-off items offered while typing.
- "Edit note" in an item's menu, or "Add note" if it has none, opens the note in a field for several lines. Saving it empty removes the note. Web addresses in the note are links below the field, such as to a product in the store, since the list itself has none to tap by accident. Lists that do not support descriptions do not get it.
- Items are shown under the section that is known for them, whatever order the list is in, and alphabetically by product. The card and Home Assistant's own list view can differ, such as after dragging by hand there, until the next time the list is sorted.
- Empty sections are only shown while dragging and in Edit sections. They are always in the "Move to" menu.
- "Not in this store" is collapsed each time the card is loaded, since it is in the way while shopping. Unlike for other sections, it is not remembered that someone opened it. It is never hidden, and says how many items it has, so that nothing is forgotten. Its heading is thinner than the others, so that it looks a little paler. A paler colour would be hard to read, since all headings already have the theme's secondary text colour. Its items look as usual, since they are still left to buy. In "Move to" there is a line above it and one below, so that it looks neither like one more part of the store nor as if it belongs with "New section…".
- Faint lines between the items, from the text on, keep each row clearly its own, and so do lines after collapsed sections. Under a mouse, the lines around what is hovered go, so that its highlight is whole. Rows are a little taller than a thumb needs, and headings are as tall, with the text in the middle.
- Tapping anywhere on a section's heading collapses it, and tapping it again opens it. A collapsed heading says how many items it hides, if any. Items added or moved to it only raise that number. It is remembered in the browser for each list and store, since it is a personal view and not shared like the sections. There is no button to collapse all, since sections that are done disappear anyway. Dragging and Edit sections fold the list as before, and afterwards it is collapsed as it was. A collapsed "Other" still explains how to teach a new store.
- A large area at the checkbox checks an item off, not the whole row, so that scrolling does not do it by accident. Checked-off items go to a collapsed group at the bottom, which shows them under section headings when opened. It says how many there are only while it is closed. A line above it, and a tint and smaller headings while it is open, keep it apart from the items left to buy. Clearing that group asks first.
- After an item is checked off, a message says so for five seconds, with Undo, since a wrong tap is hard to find among hundreds of checked-off items. Undo puts the item back as it was, with its note, also beside another amount or note of the product left to buy. Only the last item checked off can be undone, as each message replaces the one before. If checking off removed another checked-off item of the same product, Undo does not bring that one back, since the product is left to buy again.
- An item goes to the checked-off ones as soon as it is tapped, before the list has saved it, since the card should never feel slow in the store. If it cannot be saved, the item goes back and a message says why.
- Items can be checked off without a connection, since reception is often poor in a store. They go to the checked-off ones as usual, with an icon there and at the group's heading that says they wait for a connection. What waits is remembered in the browser, also if the page is loaded again, and is sent when the connection is back. Undo, or unchecking the item, takes it back. This is about a card that is already open, since Home Assistant itself may not load without a connection. Only checking off works this way.
- What waits is compared with the list before it is sent. An item that is gone or already checked off is skipped without a message, whether someone else did it or only the answer was lost. After 12 hours it is not sent, and the item is left to buy again, since it can be on the list for the next trip.
- Checked-off items are only counted until their group is opened, since there can be hundreds. Only then are they sent to the card and kept up to date.
- The card shows the list as it was last time at once, also after the page is reloaded, and updates it when the integration answers. Each to-do list is remembered on its own in the browser, without its checked-off items. It is forgotten when the list is gone, but not while Home Assistant restarts.
- Rows that are off screen are skipped by the browser until they are scrolled to, so that long lists are cheap to lay out.
- Until a store has a first correction, "Other" says how to teach it: drag items to their section, or use Move to. It cannot be closed, and is gone in every card once someone moves an item, and back if that is undone. If there is something to ask an AI Task about, it points to Sort with AI. Administrators without a chosen AI Task are told that one can suggest sections, with a link to the setup screens, or to the README if Home Assistant has no AI Task. Others are not, since they cannot choose one.
- Each item has a menu with Move to, Same as, Rename, Add note or Edit note, and Delete. Delete does not ask.
- "Same as" links the item's spelling to that of another product on the list, which keeps its sections. Each other product is offered once, alphabetically, but up to three that are written most like it come first, with a line below them. That is only where to look, never a link by itself, and the others are always there, since "courgette" and "zucchini" do not look alike. It is worked out in the card, only when the menu opens. The message after a link has Undo. A linked item's menu also has "Not the same as", which undoes the link, also one the AI suggested. The list is sorted after both. After a link, duplicates are also removed as when the list changes.
- Starts with the list's current store, or the first store if there is none. The card always says which store it shows when it sorts or adds. Without any stores, it is a plain list with a link to the setup screens.
- The store is switched in a menu by its name. Everyone gets the menu, also with one store, with "Edit sections" after the stores. Administrators also get "Edit stores" and "Add store" last, which both open the setup screens. Home Assistant has no address for editing one store, so it is not opened directly. Others do not get those two, since they cannot open the setup screens.
- "Edit sections" folds the card to the headings of all sections of the store shown, also empty ones, as while an item is dragged. Each heading but "Other" and "Not in this store" shows a drag icon, also on touch screens, since that is what the view is for. Pressing and holding a heading drags it, and the other headings glide aside to make room as it moves, or jump if the device asks for reduced motion, so that the gap is where it lands. The spot where it would land is outlined and filled, as the section an item would land in is. It goes before the first heading whose middle is below the finger, but never after "Other", since the last two cannot be moved. Lines between the headings, and a highlight under a mouse, keep each heading clearly its own row. A field at the bottom adds a section, last before "Other", and the message afterwards has Undo, which removes it again. Each change is saved at once and every card follows. "Done" goes back to the list. Lists that cannot be reordered look the same, since the card still shows them by section.
- There is no button for only sorting, since the list keeps its order, and sorting changes nothing that can be seen in the card. "Sort with AI" is shown when an AI Task is chosen and the list has products the AI can be asked about. It says so since that can cost something. The AI's answers sort the list, if it can be reordered. While the list is sorted or switched to another store, the rest of the card is dimmed and cannot be used, and says which, so that it is clear that something happens.
- The last entry in Move to is "New section…". It asks for a name, adds the section to the store shown, last before "Other", and moves the item there. Undo in the message afterwards moves the item back and removes the section again, with anything else placed in it meanwhile.
- Moving an item to another section is always remembered for that store, by anyone who may change the list. The message after a move says so, with the store's name. Undo restores exactly what was known before. There is no "just this time", since the item would have no section to stay in.
- Items are dragged by pressing and holding the row. It then lifts with a shadow, without any other highlight. Scrolling never lifts it. There is no handle, since "Move to" in the menu does the same for those who do not find dragging.
- While dragging, the list folds to the headings of all sections, also empty ones, so that they fit on the screen. Unfolded checked-off items are hidden meanwhile, heading and all, and are back unfolded afterwards, without being loaded again. The item starts out over its own heading, where the finger is. The page scrolls so that it stays there as the list folds, and near the top, where it cannot scroll that far, the rest is made up with space above the headings until the list unfolds. The headings are taller than usual, so that each is large to aim at, and all alike, so that nothing moves when another is aimed at: the item stays where the finger came in, at the top of a section coming from above and at the bottom coming from below. The section the item is over is outlined and filled. Its name moves onto the outline, in the outline's colour, and is drawn above the item, so that it is never covered. Only when letting go would put the item back, a label just above it says that it stays in its section, calmly, since nothing is wrong. More text there would be crowded. On a phone, a light tick is felt each time the section it would land in changes, as in the Home Assistant apps, so that it can be felt without looking.
- Letting go where no section is outlined, in the item's own section, or pressing Escape, puts the item back, and it stays where it was on the screen. The item fades while letting go would put it back. A finger that slips off the side of the card still counts, but a mouse that leaves the card puts the item back.
- With a mouse, pressing and moving is enough to drag, since a mouse does not scroll. Hovering a row highlights it like Home Assistant's own lists, and a row that can be dragged shows a hand and a faint drag icon. Touch screens show none of this.
- Dragging only changes the section. There is no order by hand within a section.
- "Sort with AI" asks once for all products the AI can be asked about, and is gone when they are answered. Only those who may change the list can use it. While the AI is asked, the rest of the card is dimmed and cannot be used, and says that it sorts with AI. If the AI fails, the list is left as it is and the button stays.
- Adding a product that is already there with a different amount or note asks before anything is changed: Replace, beside each such item, Add too, or Cancel. With the same amount and note, it only says that the item is already there.
- While typing in the field for adding, up to five checked-off items are offered in a box right under it and over the list, so that the list does not move, as they were written: products that start with the text first, then those that have it anywhere, alphabetically in each. Cleanup and amounts are ignored, as everywhere. One tap brings an item back, as unchecking it would. The integration looks them up after a short pause in typing, since the card only has the checked-off items while their group is open. Answers about older text are left out. With a keyboard, the arrow keys choose one for Enter to add: down from the last goes to the first, and up from the first back to what is typed. Escape or touching anything else closes the box until more is typed. Deleted and cleared items are gone, so they are not offered.
- Pasting several lines in the field for adding shows them under it, one item per line, and adds nothing yet. Each has a checkbox, ticked from the start, and one button adds those still ticked and says how many. What is unticked stays and is dimmed, so that it is easy to change back. Tapping anywhere on a line ticks or unticks it, since nothing happens to the list yet. Typing, and pasting a single line, work as before, so there is no separate mode. Empty lines are left out, and so are bullets and checkboxes at the start of a line, and lines that end with a colon, which are headings in a recipe. Amounts are kept. Lines pasted while others are shown come after them.
- Among pasted lines, one that is on the list already with the same amount is dimmed, says so and cannot be ticked. It is still shown, so that nothing seems to be lost. One with another amount or note names what is there and is added beside it, unless it is unticked. There is no Replace, and no question for each. A line that says the same as one above it is dimmed too and cannot be ticked. It is added once, if the first one is ticked.
- At most 100 pasted lines are included, and the card says if there were more. If some cannot be added, the card says why, and those lines stay to be tried again. If there is no answer, all stay, and those that were added after all are not added twice. While they are added, the field cannot be used, so that no more are pasted among them.
- After lines are added, a message says how many, with Undo for all of them.
- Two small tabs at the top right, with an icon each, switch between the list and the meals. They are beside the store's name, since a row of their own would take room from the list on every shopping trip. "Sort with AI" is on a row below them, since it does not fit beside them on a phone. While the list is switched to another store, what it waits for is shown in place of the tabs. Lists that cannot be added to have no tabs.
- The card always opens on the list, also after looking at the meals last time. It goes back to the list when the page has been in the background for ten minutes, since the app is often left open and the list is what someone wants in the store. Not sooner, so that a recipe can be copied from another app. What is typed in a meal is kept.
- The Meals view lists all meals alphabetically, with how many items each has. They are only loaded when it is opened. Ticking one or several and pressing "Add…" shows their items in place of the meals, as pasted lines are shown, before anything is added. The list is not shown below them, since the two are separate tabs. Cancelling goes back to the meals, which are still ticked, and the list is shown when the items have been added. Without any meals, it says what they are for.
- Tapping a meal's name opens it, one at a time, with its items and the buttons for changing and deleting it. Only the checkbox chooses it.
- A meal is made and changed in the same view: its name, and its items, one per row as in a notes app. The text of each can be changed, and each can be removed. The field below them is for a new one, and looks and works as the one at the list: Enter or the plus adds it. Several lines can be pasted there. There are no checkboxes, so that what is shown is what is saved. What is left in the field is saved too, as it is easy to forget to add the last one. A deleted meal is gone at once, with Undo in the message rather than a question first.
- While typing in the field for adding, up to two meals are offered above the checked-off items, with an icon of their own and how many items they have: those whose name starts with the text first, then those that have it anywhere. Choosing one adds nothing yet. It shows the items as pasted lines are shown, all ticked, so that what is already at home can be unticked. If lines are shown already, the meal's come after them.
- Whether a suggested spelling is the same product is asked under the field for adding, with Same and Not the same, until it is answered. Every card asks the same, and the list can be used meanwhile. It waits while the card asks about adding.

## Words we use

See the [glossary](../GLOSSARY.md).

## Where we test

1. **Actions, in a test Home Assistant with a real local to-do list and a fake AI.** Sort, add, correct a section, link two names. Also after a reload. Sorting, adding and duplicate cleanup also on a real Shopping List. Catches most behaviour. Misses how good a real AI is.
2. **Setup screens.** Adding and editing stores and sections, including mistakes and recovery. Misses how the screens look.
3. **Name matching on its own.** Many spelling pairs, quickly. Misses whether the rest of the integration uses it correctly.
4. **The card's connection to the integration,** when we get to the card. The card has its own tests in a real browser with a pretend Home Assistant, and is tried on a real phone. Those miss mismatches between the card and the integration.

Real AI answers are checked separately with a set of real item names, not in the automatic tests.

## Order of work

Everything up to step 6 works without AI.

1. Sort with known sections, unknown items last (done)
2. Stores and sections in the setup screens (done)
3. Name matching (done)
4. Corrections, remembered per store (done)
5. Adding without duplicates (done)
6. Card, written in TypeScript with Lit, installed with the integration and built for each release
   1. Show by section, check off, switch store and sort (done)
   2. Add, with the question about duplicates, and rename and delete (done)
   3. "Move to" menu with Undo (done)
   4. Dragging between sections (done)
7. AI for unknown items and spellings, with remembered answers
   1. Sections for unknown products, from Sort with AI in the card (done)
   2. Spellings (done)
8. One product once: checked-off items as history, and duplicate cleanup (done)
9. Checked-off items by section in the card (done)
10. Link spellings in the card (done)
11. Know common products from the start (done)
12. Optional: choose the store from the zone you are in

Later ideas: frequently bought items.

Before sharing: short videos of sorting a list, dragging an item to teach it, and setting up a store.
