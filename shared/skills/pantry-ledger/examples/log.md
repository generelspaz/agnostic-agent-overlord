# Log

EXAMPLE DATA (fictional)

| ts | event | item | normalized_name | qty | unit | category | location | use_by | source | ref | price | actor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-01-03T17:00:00-08:00 | ordered | Store Brand Large Eggs 24ct | eggs | 24 | each | eggs | fridge | 2026-01-31 | cart | EX-1001 | 5.00 | meal-planning bot |
| 2026-01-03T17:00:00-08:00 | ordered | Example Rolled Oats 1kg | oats | 1000 | g | dry goods | pantry | 2026-07-01 | cart | EX-1001 | 4.00 | meal-planning bot |
| 2026-01-03T17:00:00-08:00 | ordered | Example Baby Spinach | spinach | 200 | g | leafy greens | fridge | 2026-01-08 | cart | EX-1001 | 3.00 | meal-planning bot |
| 2026-01-03T17:00:00-08:00 | ordered | Example Whole Milk | milk | 2000 | ml | dairy | fridge | 2026-01-12 | cart | EX-1001 | 4.00 | meal-planning bot |
| 2026-01-04T10:05:00-08:00 | purchased | Order EX-1001 | | | | | | | receipt | EX-1001 | 20.00 | meal-planning bot |
| 2026-01-05T08:00:00-08:00 | reserved | eggs | eggs | 6 | each | eggs | fridge | 2026-01-31 | meal-plan | example-egg-bake.md | | meal-planning bot |
| 2026-01-06T18:30:00-08:00 | consumed | eggs | eggs | -6 | each | eggs | fridge | 2026-01-31 | recipe | example-egg-bake.md | | meal-planning bot |
| 2026-01-06T18:30:00-08:00 | consumed | Example Whole Milk | milk | -1000 | ml | dairy | fridge | 2026-01-12 | recipe | example-egg-bake.md | | meal-planning bot |
| 2026-01-07T09:00:00-08:00 | corrected | Example Baby Spinach | spinach | -200 | g | leafy greens | fridge | 2026-01-08 | check-in | out of spinach | | meal-planning bot |
| 2026-01-09T09:00:00-08:00 | tossed | Example Whole Milk | milk | -1000 | ml | dairy | fridge | 2026-01-12 | photo | fridge photo | | meal-planning bot |
