# Datum

A PLE WebSocket harness that reopens engineering deliverables and rechecks constraints after export. The declared evaluation model is `google-cloud/gemini-4-neon`. No API credentials or project inputs belong in this repository.

This branch contains the **custom agent**. The public Pi case study is tied to the [unaltered starter commit](https://github.com/Suryanshu01/datum-ple/tree/30d4262d37a76a2b1478fb10e3018a4ee4bbc669). The archived outcomes only describe that starter. No live development score has been measured for this branch.

## One task

1. The evaluator connects to `serve.py`. The organizer's `taskbridge.py` handles protocol messages, application sessions and cancellation. All project file and shell operations take place in the isolated task container.
2. The model receives the unaltered brief and work-type guidance from `method.py`. It may use shell, write, drawing crops, application search, structured calculations and a progress checkpoint. The app catalog stays outside the conversation until requested.
3. A `verify` call supplies a source locator and a read-only test. Datum executes it and registers it for replay. A later call using the same name supersedes that test. Model-authored checks are fallible and their read-only behavior is requested in the instructions, not enforced by a separate sandbox.
4. When the model proposes delivery, Datum inspects the listed files and by default reruns up to ten registered commands. A failed test can return the candidate for repair up to three times. With enough time and turns, substantive work receives one fresh review by the same model. For file-only tasks the reviewer starts with the brief and the file inventory without the original answer. App or text work includes the proposed message.
5. The bridge returns the final summary. A saved checkpoint is available if cancellation cuts the run short. The model receives both turn and wall-clock reminders. An interrupted response is never executed as a tool request.

## Engineering checks

- `margin` normalizes compatible quantities and compares the adverse endpoint of an uncertainty interval to a one-sided limit. An absolute temperature must be converted separately. Apparent power and real power have different dimensions here.
- `reconcile` accepts a schedule of decimal amounts from an issued document and an independent calculation. The tool checks each line against its tolerance, sums before rounding and tests the reported total at the requested precision. It also shows the alternative result of rounding each line first.
- `clearance` minimizes a quadratic distance on every subinterval of a 3D segment between obstacle planes. Subtracting insulated radius and required gap yields signed clearance for a capsule and a solid axis-aligned box.
- `separation` compares full rectangular envelopes using the largest clear coordinate gap. A pair already clear on a transverse axis cannot constrain movement along the selected axis. Otherwise the faces and required gap define an open interval of forbidden translation. The nearest forbidden intervals on each side of zero bound the current feasible placement. Opposite independent errors of ±u consume 2u of relative clearance. This rule is distinct from Euclidean distance. With several selected axes, each gap can shrink by twice the independent placement tolerance. The pair with the least remaining clearance provides a witness. Recheck other obstacles and connections after any change.
- `audit` screens for absent, empty, linked and malformed files. Depending on format it reads archive paths and CRCs, sheet names, formula-cache state, JSON, Python syntax, or PDF and STEP markers. Missing formula caches or spreadsheet errors trigger a review of each new file version. It does not validate an entire IFC model, evaluate formulas or prove engineering adequacy. The reproduction commands and project sources still matter.

## Reproduction

Use Python 3.12. From this repository run the offline suite with `uv run --no-project --with-requirements requirements.txt python -m unittest discover -s tests -v`. The tests use invented examples and scripted responses. They have no benchmark scores.

From a separate checkout of [Google PLE](https://github.com/google-research/ple), run the following, adjusting the sibling path as needed. Configure Docker, Harbor, gated data access, a model proxy and a judge as described in [the evaluator documentation](https://github.com/google-research/ple/blob/main/eval/README.md). The check and evaluation commands can incur costs.

```bash
uv run python -m kit validate ../entry
uv run python -m kit check ../entry
uv run python eval/run.py ../entry
uv run python -m kit artifacts ../entry
git -C ../entry add -A -- artifacts
git -C ../entry commit -m "Add unedited PLE development exports"
uv run python -m kit check ../entry
git -C ../entry rev-parse HEAD
```

## Settings and scope

`DATUM_TURNS` defaults to 96. `DATUM_REVIEW` and `DATUM_REPLAY` default to 1. Set either to 0 for a controlled ablation in a separate copy. `DATUM_CONTEXT_CHARS` is an approximate compaction threshold. `DATUM_VISION` can explicitly enable or disable image input for a local model. `DATUM_MAX_OUTPUT` caps one answer, including model reasoning where applicable. These are model request controls, not a dollar budget. A local-only model can use the [documented kit settings](https://github.com/google-research/ple/blob/main/docs/models.md).

Code is licensed under Apache-2.0. See NOTICE for attribution. Original documentation is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This system is for benchmark evaluation. Project decisions require qualified human review.
