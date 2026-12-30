30d4262d37a76a2b1478fb10e3018a4ee4bbc669

[Entry repository](https://github.com/Suryanshu01/datum-ple) · Pi 1.1.0 · `google-cloud/claude-opus-5-5` · [Reproduce the analysis](https://github.com/Suryanshu01/datum-ple/tree/study)

Move a cable tray and a power busway 5 mm farther apart and each can tolerate 34% more installation error. That was my first result. Then I let both systems move east and west as well as north and south. The gain fell to 10%. At the far end of the room, a bend I had left alone now controlled the design.

The same problem showed up in a cost estimate. Seven line items passed the agent's check. Recomputing their total changed the number printed in the report.

I used the [organizers' unchanged Pi template](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f) and its 29 archived outcomes. My contribution is an audit of the issued files, two reproducible engineering experiments and an implementation of the resulting checks. All scores below come from the organizers. I ran the checks offline without a new model or judge run.

## What Pi can recover

![Figure 1. Pi's tool loop and the separate post-delivery audit](https://raw.githubusercontent.com/Suryanshu01/datum-ple/study/reference-study/01-architecture.png)

The evaluator sends a brief, working directory and available applications over a WebSocket. Pi starts a single session at maximum thinking effort. A relay sends shell, file and application requests into the isolated project. Each observation goes back to the same session. Pi can compact long conversations and retry transient failures up to six times.

The wrapper reserves up to 90 seconds for shutdown and keeps the latest nonempty assistant reply. Cancellation can leave a plausible progress message alongside an empty output directory. An engineer taking over at that point needs a usable drawing or schedule and a list of open decisions.

I examined 2,441 recorded steps and 2,691 tool calls. The [archived manifest](https://github.com/Suryanshu01/datum-ple/blob/30d4262d37a76a2b1478fb10e3018a4ee4bbc669/artifacts/manifest.json) mixes two run labels. Its mean is **0.4912**. The separate leaderboard evaluation of this pairing scores 0.474.

![Figure 3. Credit and export status by discipline](https://raw.githubusercontent.com/Suryanshu01/datum-ple/study/reference-study/03-failures.png)

- **Civil and electrical** averaged 0.617 and 0.482 across nine tasks each. The foundation study and solar witness package both ended on a shell call with no exported file. Only those two logs ended on a tool call. The foundation grader ignores the final message. The solar grader could read a progress update. Both earned zero.
- **Mechanical** averaged 0.448 across seven tasks. Both data hall tasks earned zero with a routing program present. The first recorded writes to `solution.py` came at steps 91 of 124 and 123 of 160. The second program was written five times, last at step 158.
- **Structural** averaged 0.305. All four results were partial. Across disciplines, 23 partial results account for **72.9% of lost points**. Two tasks earned full credit.

All 39 files passed basic format and integrity screening. A file check alone would miss both routing zeros. Recovering both empty outcomes perfectly could add at most 0.069 to the mean. Improving each partial result by 0.087 would add about as much. The logs establish neither the causes of the zeros nor the gains a repair would earn.

## Which dimension sets the limit?

In the [offset hall](https://github.com/Suryanshu01/datum-ple/tree/30d4262d37a76a2b1478fb10e3018a4ee4bbc669/artifacts/data-hall-mep-routing-offset), the program puts sprinkler deflectors at 3,024.6 mm. Subtract the specified 460 mm clearance and only 2,564.6 mm remains, 35.4 mm below the headroom requirement. The agent routed the services under the floor.

I parsed the program's coordinates without executing it. The five tray and five busway sections overlap in elevation. For all 25 pairs I kept the program's rule that at least one axis must provide 300 mm of clear space. At the entry the centerlines are 720 mm apart. Subtract half of each width, 683 mm and 128 mm, and the faces are **314.5 mm apart**. Opposing shifts of 8 mm each reduce that to 298.5 mm.

![Figure 4. Independent Y shifts reveal failures hidden by moving both services together](https://raw.githubusercontent.com/Suryanshu01/datum-ple/study/reference-study/04-sensitivity.png)

I moved each system independently along Y from −20 to +20 mm in 1 mm steps. A centerline test passed all 1,681 placements. Using full widths exposed **487 failures**. Moving both services together passed all 41 shared offsets. A second calculation intersecting the allowed face intervals agreed on every grid point.

The allowable relative Y shift spans −24.5 to +14.5 mm around the original layout. Moving the tray −2.5 mm and busway +2.5 mm centers that interval. This raised the symmetric allowance per service from 7.25 to 9.75 mm. I initially would have stopped here.

![Figure 5. At ±9 mm per axis only the third design retains the required gap](https://raw.githubusercontent.com/Suryanshu01/datum-ple/study/reference-study/05-placement.png)

| Design | Y allowance | X and Y allowance | Worst gap at ±9 mm |
|---|---:|---:|---:|
| Original | ±7.25 mm | ±7.25 mm | 296.5 mm |
| Spread by 5 mm | ±9.75 mm | ±8.00 mm | 298.0 mm |
| Also move east return 3.5 mm | ±9.75 mm | ±9.75 mm | 301.5 mm |

In two dimensions the east return has only 316 mm of clearance after the first change. Its 16 mm margin splits into 8 mm per service. Moving that leg of the busway 3.5 mm east adds 7 mm of total route length and recovers the full gain.

Each row covers 41⁴ = 2,825,761 rigid placements. I enumerated 81 relative offsets per axis, weighting each offset by 41 minus its absolute value. In the original layout the Y-only check misses 358,200 failing placements. This grid measures sensitivity. It gives no installation probabilities.

I would ask the coordinator to confirm the wall entry before moving anything. The required center spacing is 705.5 mm, so a common entry mark needs at least ±352.75 mm of tolerance for this arrangement. Supports, connections, other obstructions and the exported 3D model also need review.

## Seven green checks and one dollar

At step 88 of the [conveyance estimate](https://github.com/Suryanshu01/datum-ple/tree/30d4262d37a76a2b1478fb10e3018a4ee4bbc669/artifacts/mv-conveyance-study), Pi accepted each recalculated line within one dollar of the saved amount. The workbook had 383 formulas without cached values. I independently summed columns G through J of the seven selected alternatives and compounded the seven markup factors using decimal arithmetic. The results agreed with the logged recalculation to the cent.

All seven differences pointed the same way. The largest was just $0.133. The saved amounts summed to $1,295,288.08. The recalculation gave $1,295,288.6029. At the report's precision, **$1,295,288 became $1,295,289**. Line C06 alone crossed a rounding boundary.

A dollar is immaterial here. A total near an approval threshold would deserve a different response. I would reconcile the issued total at its displayed precision, show the difference and report whether any decision changed.

## Where extra compute helped

![Figure 2. Best published mean at successive cost limits across 75 priced configurations](https://raw.githubusercontent.com/Suryanshu01/datum-ple/study/reference-study/02-cost.png)

The [PLE development leaderboard](https://ple-bench.com/leaderboard?set=dev) reports 29-task means. I compared seven harnesses on 11 models listed on Kaggle, retrieved 30 December 2026. Each cell gives score and USD per task. The Neon–Pi cost is estimated.

| Model | Pi | Hermes | Change |
|---|---:|---:|---:|
| Gemini 4 Hydrogen | 0.502 / 3.82 | 0.502 / 7.56 | 0.000 |
| Gemini 4 Neon | 0.563 / ~8.78 | 0.599 / 13.01 | +0.036 |
| Gemini 4 Carbon | 0.449 / 13.48 | 0.507 / 15.49 | +0.058 |
| Claude Opus 5.5 | 0.474 / 13.29 | 0.526 / 17.17 | +0.052 |
| Gemini 3.8 Flash | 0.270 / 2.24 | 0.186 / 2.26 | −0.084 |

Across all 11 pairs, Hermes scored higher six times, lower four times and tied once. The median change was +0.002. Flash lost 0.084 at almost identical cost. I would test a review step on a smaller model before making it mandatory.

Of 77 combinations, 75 had prices, including five estimates. The best mean below $4 was 0.502. Below $9 it reached 0.591 with Neon and Antigravity in 44 minutes. Neon and Hermes took 61 minutes and $4.17 more for another 0.008. Model, harness and budget vary together, so these observations cannot isolate a token effect.

Only three archived traces reached their final tool-free step by step 48, 18 by 96 and 27 by 160. These are observed endpoints. A shorter budget could change the whole strategy. I would save a first usable candidate early, then spend the remaining time replaying checks against the issued files.

## Reproduction and limits

The [study branch](https://github.com/Suryanshu01/datum-ple/tree/study) contains the scripts, inputs for the cost chart and per-task tables. The pinned [Google kit](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3) accepted the starter artifacts with 28 usable folders, one empty and an older dev-set warning. It found no edited exports. The full Docker and model-backed check remains unverified.

The [separate Datum prototype](https://github.com/Suryanshu01/datum-ple/tree/962b4d29f745ba5390bdcb20ef9a61bab00c8520) implements the separation and reconciliation checks, checkpointing and a fresh review. The entry commit runs Pi. Datum has no measured benchmark score.

*The PLE authors supplied the starter, traces and published scores. ChatGPT assisted with code, analysis, figures and writing. Original study text and figures are licensed under CC BY 4.0.*
