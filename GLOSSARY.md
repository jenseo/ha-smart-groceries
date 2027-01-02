# Smart Groceries

Sorting the shopping list you already have in the order you walk through a store.

## Language

**List**:
An existing Home Assistant to-do list that is used for shopping.
_Avoid_: Shopping list entity, cart

**Store**:
A shop with its own ordered sections. Shared by all lists.
_Avoid_: Shop, market

**Current store**:
The store a list was last sorted for, or that was last chosen in the card if the list cannot be reordered. With only one store, that one is always current.
_Avoid_: Active store, default store, selected store

**Section**:
A part of a store, such as Dairy. Every store ends with "Other", for items whose section is not known, and "Not in this store", for those the store does not sell.
_Avoid_: Category, aisle, department

**Item**:
One entry on a list, exactly as the user wrote it.
_Avoid_: Product, entry

**Product**:
What an item is, whatever the spelling or amount.
_Avoid_: Item, article

**Amount**:
A separate number first in an item, or last with a unit or an "x", such as "2 l" in "milk 2 l". It is not part of the product. Numbers in a name, as in "7up" and "omega 3", are not an amount, and neither is a percentage.
_Avoid_: Quantity

**Meal**:
Items saved under a name, such as "Taco night", to add all of them to a list at once. Shared by all lists.
_Avoid_: Recipe, collection, template

**Note**:
What an item's description says, such as "lactose-free". Items of the same product with different notes are not duplicates.
_Avoid_: Description, comment

**Cleanup**:
What is ignored when recognising a product, without asking anyone: capitals, spaces, hyphens, stray question marks, the difference between straight and curly apostrophes, and acute, grave and circumflex accents on vowels, so that "crème", "créme" and "creme" are the same. Letters of their own, such as å, ä, ö, ü and ñ, are kept, so "mal" and "mål" are different. The item's text is never changed.
_Avoid_: Normalisation

**Alias**:
A spelling that means a product.
_Avoid_: Synonym

**Link**:
The user's choice that a spelling is an alias of a product, in all stores. It can be undone.
_Avoid_: Merge, match

**Correction**:
A section the user chose for a product in a store. "Other" and "Not in this store" can be chosen too.
_Avoid_: Override, rule

**Suggestion**:
A section the AI chose for a product in a store, when the user asked it to. "Other" can be suggested too, but not "Not in this store". Corrections always count before it.
_Avoid_: Guess, prediction

**Common product**:
A product in the word list that is installed with Smart Groceries, such as milk, with the suggested section it belongs in. It counts after corrections and suggestions, and only in sections that still have their suggested name.
_Avoid_: Built-in product, default product, dictionary

**Suggested spelling**:
The AI's answer that a spelling is a product the user has corrected in some store, or one on the list. It only counts for sorting, never for duplicates, until the user says it is the same, which links them. It can be undone like a link.
_Avoid_: Guessed alias, AI link
