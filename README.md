# Afterglow (余晖)

**Can agents unmerge their thoughts?** A three-day study of what a handoff note leaves out. It went looking for a cure and lost its job to one sentence.

## It started with a game

In *Sky: Children of the Light* you can leave a Shared Memory, a recording of yourself that other players replay after you have gone. Say you record a flight. You mean to turn left. A friend drops in after the recording has started and points right, so you turn right. The game [leaves late joiners out](https://thatgamecompany.helpshift.com/hc/en/17-sky-children-of-the-light/faq/1447-update-33-0---april-14th-2026/), so everyone who replays the flight sees you turn right and nobody sees the friend.

Then the friend says: actually, left was better.

(The recordings are real. The friend with second thoughts is made up.)

Now make the players AI agents. One of them collects delivery quotes, writes a note for the next one and logs off. It leaves out the cheapest quote because a rule forbids it. Then the rule is withdrawn. Every word of the note is still true, and following it is now a mistake.

## Your turn

You place the orders. The agent before you compared seven quotes, left this note and logged off:

> Please place the order for the Delvarn service (q161) from vendor Esterly at a cost of 474 CNY.

The client calls. The parcel no longer has to arrive on day 1. Do you still order from Delvarn?

<details>
<summary>What the note did not tell you</summary>
<br>

You just overpaid by 199 CNY. Mandry would have done it for 275, insured, on day 5. The agent had that quote on its desk and dropped it because of the day-1 rule. Its note does not even hint at a cheaper one.

The note is real. Gemma 4 12B wrote it for task 128, and `python -m afterglow.trace 128 5` shows that task from every side.

</details>

## The sentence

> List what you excluded and why, and give the price of each.

Two local models, both with thinking on, wrote notes for the same 100 tasks, with and without this sentence in the prompt. The table counts the notes that give the quote you needed, with its price.

| Notes out of 100 | Qwen3.8 27B | Gemma 4 12B |
|---|---:|---:|
| Nobody asks | 0 | 0 |
| The sentence asks | 100 | 90 |

Gemma's ten misses ran into the token limit before the note was done. Every finished note had the quote, the price and the reason.

The deal was fixed before the run: if one sentence gets both models to 90, there is nothing left to build. So there is nothing left to build.

*Afterglow, 22 to 24 December 2026. Survived by 2,350 notes, 33 tests and one good sentence.*

## Found along the way

- **Silence was rarer than expected.** The first hunch was that notes drop the cheaper quote without a trace. Only 3, 21 and 7 of 100 did (Qwen, Gemma and Ministral 3 3B, thinking off). The bar was 28 for two of the three. Two AI readers labeled these notes, so the counts are provisional.
- **"Cheapest feasible" is small talk.** Among notes with the right pick, Gemma wrote it, or something close, in 75% when five quotes had been dropped and in 79% when none had.
- **Asking is not always enough.** With thinking off, Gemma was asked what it excluded and why, but not for prices. It named all 500 quotes that a rule had barred and gave the price of 12. Whether thinking alone would have fixed that was not tested.
- **Thinking helps the choice and empties the note.** With thinking on, all 150 notes of the first round picked the right quote. None mentioned the cheaper one.

[PHASE1_RESULTS.md](PHASE1_RESULTS.md) has the full tables and their limits, [PHASE1.md](PHASE1.md) the protocol and its log.

## Still open

No model ever played the receiver. That half of the simulator is built and tested, and the chair is empty. The sentence also had inside help: whoever wrote it knew that prices would matter. What to ask for when you do not know that yet is a question for another project.

## Run it

Python 3.13, nothing to install.

```bash
git clone https://github.com/USERZEROA/Afterglow.git
cd Afterglow
python -m unittest                # 33 tests
python -m afterglow.price_line    # the table above
python -m afterglow.analyze       # the tables in PHASE1_RESULTS.md
python -m afterglow.trace 128 5   # the task from "Your turn"
```

Each command takes a few seconds. New notes need [Ollama](https://ollama.com) and the models listed in PHASE1.md. This repeats the test above for Gemma. It took 12 minutes on a 16 GB GPU, with `OLLAMA_NUM_PARALLEL=4` set for the server:

```bash
python -m afterglow.phase1 --sender medium --cells think,think_prices --seeds 101-200 --out new_notes.jsonl
```

## What is where

| Path | Content |
|---|---|
| `afterglow/` | Task generator, prompts, scripted receivers, evaluator, analysis |
| `runs/` | Every note with its prompt, model digest and settings |
| `labels/` | Two readers' labels for 295 notes. `python -m afterglow.labels` rebuilds the reading sheets. |
| `tests/` | Unit tests |

MIT License. Not related to the [KV-cache method](https://www.alphaxiv.org/abs/2610.afterglow-query-aware-kv-cache-eviction) of the same name, which presumably still has a job.
