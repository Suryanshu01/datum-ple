# Datum | The 5 mm fix that failed a second test

[Read the study](https://github.com/Suryanshu01/datum-ple/blob/study/reference-study/writeup.md) · [Entry on main](https://github.com/Suryanshu01/datum-ple/tree/30d4262d37a76a2b1478fb10e3018a4ee4bbc669) · [Custom prototype](https://github.com/Suryanshu01/datum-ple/tree/962b4d29f745ba5390bdcb20ef9a61bab00c8520)

The two checks in this study start from exported files. One reconstructs a power busway and a cable tray, then determines which bend governs placement tolerance. The other reconciles a seven-line estimate against its reported total. The evaluation code can be rerun without a model, a judge, a Docker daemon or the gated project inputs.

![A second direction cuts the apparent tolerance gain from 34% to 10%](https://raw.githubusercontent.com/Suryanshu01/datum-ple/study/reference-study/05-placement.png)

## Run the analysis

Use Python 3.12, Git and uv. Work from this branch's root or the Datum folder of the offline bundle. Use a clean folder for each checkout. A pinned copy of Google PLE is only needed for its public domain labels and for the optional artifact check.

```bash
git clone https://github.com/Suryanshu01/datum-ple.git pi-reference
git -C pi-reference checkout --detach 30d4262d37a76a2b1478fb10e3018a4ee4bbc669
git clone https://github.com/google-research/ple.git ple
git -C ple checkout --detach 40357c967e22240509792623c54ffd4a61e044d3
python3 reference-study/audit.py pi-reference
uv run --no-project --with openpyxl --with pyyaml python reference-study/evidence.py pi-reference ple
uv run --no-project --with matplotlib python workflow/study_plots.py
(cd ple && uv run python -m kit validate ../pi-reference)
(cd ple && uv run python -m kit artifacts ../pi-reference)
```

The [organizers' README](https://github.com/physical-engineerings-last-exam/submission-template/tree/22c26a93a9e4974b16e4351faab0e860ff9fb24f) permits use of the unchanged starter with its existing outputs. The Git tree at the entry commit matches all 112 files at that upstream revision. Both trees have ID `100b3daedbc094f803ae9a4aed0cce40f8073997`. The kit artifact check accepted the archive with an older dev-set warning. It found 28 usable folders, one empty folder and no edited artifacts. The full live kit check needs Docker and a model endpoint and remains unverified. This branch is supporting material. Only the linked entry commit represents the Pi harness.

## Evidence

All paths below are relative to `reference-study/`.

| File | Contents |
|---|---|
| `data/public-manifest.csv`, `data/traces.csv` | Per-task rewards, file counts, run labels, tool totals and terminal actions, derived from the public Pi template. |
| `data/estimate.csv` | The seven selected estimate lines. Prices use the original component columns and decimal markup factors. The calculation agrees with the recalculation at step 88 within half a cent. |
| `data/offset-sweep.csv`, `data/audit.json` | 1,681 independent Y placements, face and centerline tests and a continuous interval check. |
| `data/placement.csv` | Three designs and 2,825,761 rigid X/Y placements for each. The program counts equal relative offsets by multiplicity and checks rectangle separation by two methods. |
| `data/kaggle-models.csv` | Snapshot transcribed from the [official dev leaderboard](https://ple-bench.com/leaderboard?set=dev) on 30 December 2026. Seven harnesses, 11 models, five estimated costs and two omitted costs. |
| `data/evidence.json` | Rebuilt summary, discipline breakdown, completion counts, reconciliation evidence, placement and cost results. |

The program parses literals from the archived solution without executing any of it. It uses the full original widths, the common elevation band and the largest clear coordinate gap specified by the archived program. The candidate changes address only separation between the two systems. They do not establish that the full model meets all design requirements. Step counts describe recorded trajectories. No spending or score is inferred from a truncated trajectory.

Original analysis code is available under [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Original text and figures are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original PLE materials and leaderboard are credited to their respective authors. ChatGPT assisted with the analysis, code, figures and writeup.
