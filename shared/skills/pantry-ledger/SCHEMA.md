# Pantry Ledger schema

Schema version: `1.0.0` (SemVer).

The column layout may change as the ledger is used. Column changes are versioned with SemVer: adding an optional column is a MINOR change, renaming or removing a column or changing an event's meaning is a MAJOR change, and wording fixes are PATCH changes. Record the schema version in the spreadsheet so readers can tell which layout they are reading.

All example data in this document and in [`examples/`](examples/) is fictional.

## Log tab

Append-only. One row per event.

| Column | Meaning |
| --- | --- |
| `ts` | When the event was recorded, ISO 8601 with offset. |
| `event` | One of `ordered`, `purchased`, `reserved`, `consumed`, `expired`, `tossed`, `corrected`. |
| `item` | The item name as written on the cart, receipt, recipe, or check-in. |
| `normalized_name` | The recipe library ingredient name, resolved through the alias map. |
| `qty` | Quantity for this event. Negative for removals. For `corrected`, the signed adjustment. |
| `unit` | Unit of `qty`, such as `each`, `g`, `ml`, or `pack`. |
| `category` | Food category, used for the default shelf life. |
| `location` | `fridge`, `freezer`, or `pantry`. |
| `use_by` | Date the item should be used by. |
| `source` | What produced the event: `cart`, `receipt`, `meal-plan`, `recipe`, `photo`, `check-in`, or `expiry-sweep`. |
| `ref` | Order id, recipe file name, or the Log row being corrected. |
| `price` | Line price when known. Budget totals use Spend, not this column. |
| `actor` | The bot or person that reported the event. Only the meal-planning bot writes the row. |

## Items tab

Calculated from the Log. Rebuilt by the writer, never edited by hand.

| Column | Meaning |
| --- | --- |
| `normalized_name` | The recipe library ingredient name. |
| `item` | The most recent display name. |
| `qty_on_hand` | Current quantity, including incoming ordered stock once purchased. |
| `qty_reserved` | Quantity planned into meals that are not cooked yet. |
| `qty_available` | `qty_on_hand` minus `qty_reserved`. |
| `unit` | Unit of the quantities. |
| `category` | Food category. |
| `location` | `fridge`, `freezer`, or `pantry`. |
| `use_by` | Earliest `use_by` among the stock on hand. |
| `updated_ts` | `ts` of the last Log event that changed this row. |

## Spend tab

One row per order. Read by the finance bot.

| Column | Meaning |
| --- | --- |
| `ts` | When the receipt was processed. |
| `order_id` | The order id used to match the receipt to the cart. Unique in this tab. |
| `ordered_on` | Date of the order. |
| `receipt_total` | The total from the receipt. |
| `currency` | Currency code. |
| `source` | Always `receipt` for recorded totals. |
| `actor` | The writer that recorded the row. |

## Alias map

| Grocery name (example) | `normalized_name` | qty | unit |
| --- | --- | --- | --- |
| Store Brand Large Eggs 24ct | `eggs` | 24 | `each` |
| Example Rolled Oats 1kg | `oats` | 1000 | `g` |

## Default shelf life by category

Example defaults, in days after purchase. A photo or check-in can override the resulting `use_by`.

| Category | Location | Default days |
| --- | --- | --- |
| eggs | fridge | 28 |
| dairy | fridge | 10 |
| leafy greens | fridge | 5 |
| frozen | freezer | 90 |
| dry goods | pantry | 180 |

## Example data

See [`examples/items.md`](examples/items.md), [`examples/log.md`](examples/log.md), and [`examples/spend.md`](examples/spend.md).
