---
name: pantry-ledger
description: Use when an agent needs to know what food is on hand, record grocery orders, receipts, cooked meals, or corrections, build a grocery cart from a meal plan, or report grocery spend and food waste.
---

# Pantry Ledger

The Pantry Ledger is an event-driven shared capability that tracks food on hand. One writer records every change as an event in an append-only log, and the current stock is calculated from that log. Other agents read the result instead of keeping their own copies.

Schema version: `1.0.0`. See [SCHEMA.md](SCHEMA.md) for tabs, columns, and example data.

## Roles

| Role | Access |
| --- | --- |
| Meal-planning bot | The only writer. Appends events to the Log and Spend tabs and recalculates Items. |
| Other bots | Read only. They ask the meal-planning bot to record a change. |
| Finance bot | Read only, and only the Spend tab. |

Exactly one bot writes. If two bots could write, the log could disagree with itself, so every other bot routes its observations to the meal-planning bot.

## Storage

A spreadsheet with three tabs:

- **Items**: the calculated current on-hand stock, one row per normalized item and location.
- **Log**: append-only events. Rows are never edited or deleted. A mistake is fixed by appending a `corrected` event.
- **Spend**: one row per order, with the total from the receipt.

A spreadsheet works well because people can open it, and it keeps the log auditable. The pattern does not depend on a specific spreadsheet product.

## Events

| Event | Written when | Effect on stock |
| --- | --- | --- |
| `ordered` | The user approves a grocery cart. One row per cart line item. | Adds the ordered quantity as incoming stock. |
| `purchased` | A receipt email is matched to the order by order id. | Confirms the order and records the real total in Spend. Receipts may show totals only, so line items come from the approved cart. Items marked out of stock or substituted on the receipt get a `corrected` event. |
| `reserved` | An item is planned into a meal. | Marks quantity as reserved so it is not planned twice. |
| `consumed` | A meal is marked cooked. | Subtracts the cooked recipe's ingredient amounts and clears the matching reservations. |
| `expired` | The weekly expiry sweep, or a check-in, finds an item past its `use_by`. | Removes the quantity and counts it as waste. |
| `tossed` | The user says an item was thrown out. | Removes the quantity and counts it as waste. |
| `corrected` | A photo reconcile, a substitution, an out-of-stock item, or a chat check-in shows the stock is wrong. | Sets or adjusts the quantity to what was observed. |

## Triggers

- **Cart approval.** The user approves the proposed cart. The meal-planning bot appends `ordered` rows from the cart line items.
- **Receipt email.** A receipt arrives from the grocery delivery service. The meal-planning bot matches it to the order by order id and appends `purchased` plus the Spend row.
- **Meal marked cooked.** The meal-planning bot looks up the recipe with [recipe lookup](../recipe-lookup/SKILL.md) and appends `consumed` rows for its ingredients.
- **Fridge or pantry photo.** Used for correction only, never as the source of truth. The bot compares what it sees with Items and appends `corrected` rows for differences.
- **Chat check-ins.** "Out of X" sets that item to zero. "Used the last X" sets it to zero. Either one is a `corrected` event, and a check-in can also override an item's `use_by`.
- **Weekly expiry sweep.** Once a week, the meal-planning bot appends `expired` rows for items whose `use_by` has passed and are still on hand.

## Names and shelf life

- `normalized_name` uses the recipe library's ingredient vocabulary plus an alias map, so grocery names and recipe ingredients line up. For example, "Store Brand Large Eggs 24ct" becomes `eggs`, qty `24`, unit `each`.
- Each item gets its own `use_by`. When nothing better is known, it is the purchase date plus a default shelf life for the item's category. A photo or a check-in can override it.

## Rules

- **Idempotency.** Process each order id once. Before appending `ordered` or `purchased`, check the Log for that order id in `ref`, and skip the event if it is already there.
- **Cart rule.** Proposed quantity = the recipe's needs minus on-hand minus reserved. Never propose a negative quantity. Send the proposed cart to the user for approval before anything is ordered.
- **Budget.** Totals come from receipt totals, not cart estimates. The finance bot reads Spend only.
- **Waste.** Waste is the sum of `expired` and `tossed` quantities, valued at their recorded prices when prices are known.
- **Corrections.** Never edit a past Log row. Append a `corrected` event that references the row it fixes.
- **Unavailable data.** If the spreadsheet or the recipe library cannot be reached, say so and stop rather than guessing stock.

## Small first step

1. Create the spreadsheet with the three tabs from [SCHEMA.md](SCHEMA.md).
2. Name the meal-planning bot as the only writer.
3. Record one approved cart as `ordered` rows, then match its receipt as `purchased`.
4. Mark one cooked meal and check that Items drops by the recipe's ingredient amounts.
