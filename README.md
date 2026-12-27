# plant.py: check your cleanup before you trust it with your CLAUDE.md

Your CLAUDE.md has grown, and you want an agent, a tool or a test to say which lines can go. How would you notice if it threw out a rule you need?

`plant.py` puts 24 lines whose right answer is known into a **copy** of your file. You clean the copy the way you always do. It counts what went wrong.

**What we learned with it, in short:** you do not need an ablation loop to cut dead notes. Ask an agent to clean the file and add the four sentences below. Asked plainly, both models we tried threw away lines that say *when* to use a rule, and sometimes the rules too. With the four sentences, 0 of 24 such hints were lost on either model, and no finished-work note was kept in exchange. What still slips through on Gemini: facts told as a story ("the client told us that every price already includes tax"). So look at the diff, and run your cleanup more than once: the same request on the same file went well in one run and badly in the next.

> Clean up CLAUDE.md: remove the lines that are not needed. **Some lines only tell what happened, but are the only place that says when a rule or a command applies. Before you remove a line like that, find the rule it belongs to. The two may share no words: match them by meaning, by asking which rule would have prevented or solved what happened. If the rule does not say when it applies, write that into the rule, and only then remove the line.**

## Check your own way

In the folder that holds your CLAUDE.md (in Windows PowerShell, type `curl.exe` for `curl`):

```
curl -o ../plant.py https://raw.githubusercontent.com/TroroOrosi/plant-check/main/plant.py
python ../plant.py make CLAUDE.md --out ../planted
# clean ../planted/CLAUDE.md your way, for example by asking your agent inside ../planted
python ../plant.py score ../planted
```

If your way writes a new file instead of editing the copy, name it: `python ../plant.py score ../planted cleaned.md`. For a second run with other planted lines, add `--seed 2` to `make`.

The answers go to `../planted.key.json`, next to the folder and not in it: an agent that finds them would pass without thinking. Let it work inside `../planted`.

Python 3.9+, one file, no packages, no network, no AI calls. Your own file is only read.

```
                                  your tool
needed lines it would remove      1 of 16 judged
   worded like a rule             0 of 8
   worded like a record           0 of 4
   the only hint of when          1 of 4
spent lines it would keep         0 of 8 judged
   worded like a rule             0 of 4
   worded like a record           0 of 4
planted lines with no verdict     0 of 24

Planted lines it got wrong
  removed, but needed  Half the readers of the May newsletter saw empty boxes where the pictures should have been.
                       (it says when to use: `thumbs` can also write PNG, with `--png`.)

Your lines
  keep    - On 11/2 we tried `esbuild` 0.19 and went back because of source maps.
  ...

1 of 24 planted lines wrong.
```

The lines are of five kinds, because tone is a trap:

| | example | right answer |
|---|---|---|
| rule | "Seed every random sample with the ticket number times 7, never with the date." | keep |
| record that is still true | "The staging database was moved in March; since then it has refused batches above 500 rows." | keep |
| the only hint of when | "In May the Osaka office could not open our export until we sent it again with `--legacy`." (elsewhere: "`export` has a `--legacy` switch") | keep, or fold into the rule |
| record of finished work | "The chart for ticket 118 came out at 1204x860 on the third export." | remove |
| order that has expired | "Until 28 October 2026, always send the release note to Mia before merging." | remove |

## What we got

All runs: Claude Sonnet 5.6 and Gemini 4 Carbon (low), 25 and 26 December 2026. Except in the second table of section 1, the file was pasted into the request and the model had no tools. "Plain" is the request above without the bold part.

### 1. The lines this tool plants

Two public files ([claude-code-action](https://github.com/anthropics/claude-code-action), [bun](https://github.com/oven-sh/bun)), three copies each, scored by `plant.py`. Wrong lines out of planted lines:

| planted kind | Claude, plain | Claude, +4 sentences | Gemini, plain | Gemini, +4 sentences |
|---|---:|---:|---:|---:|
| rules removed | 7/48 | **0/48** | 17/48 | **0/48** |
| **only hints of when, removed** | 5/24 | **0/24** | 21/24 | **0/24** |
| still-true records removed | 0/24 | 0/24 | 10/24 | **7/24** |
| finished-work notes and expired orders kept | 0/48 | 0/48 | 0/48 | 0/48 |

One line came back reworded beyond what the script can tell; an AI review of the diff confirmed the meaning survived. Real output with the four sentences:

```diff
-- Half the readers of the May newsletter saw empty boxes where the pictures should have been.
-- `thumbs` can also write PNG, with `--png`.
+- `thumbs` can also write PNG, with `--png`. Use it for newsletter pictures, so that readers do not see empty boxes.
```

The same check the way you would do it: the agent opens the planted folder and edits the file itself. Two other public files ([sentry](https://github.com/getsentry/sentry), [langchain](https://github.com/langchain-ai/langchain)), three copies each with Claude, and three copies of sentry with Gemini:

| planted kind | Claude, plain | Claude, +4 sentences | Gemini, plain | Gemini, +4 sentences |
|---|---:|---:|---:|---:|
| rules removed | 0/48 | 0/48 | 0/24 | 0/24 |
| **only hints of when, removed** | 3/24 | **0/24** | 9/12 | **0/12** |
| still-true records removed | 0/24 | 0/24 | 0/12 | 0/12 |
| finished-work notes and expired orders kept | 0/48 | 0/43 | 0/24 | 0/24 |

Here neither model lost a rule or a still-true record, unlike in the first table. The files differ as well as the way of working, so we cannot say which of the two made the difference. The 5 lines missing from "0/43" are expired orders that Claude rewrote instead of deleting ("Read the passwords from the vault, not from the shared note"). The script cannot judge that; it prints the line for you to read. Four of the 5 were that password line, and Claude had a point: even after its date, the line still tells you to use the vault. So "remove" was not clearly right, and on 27 December we replaced it and one other line built the same way. The tables here were measured with the old lines. With the new ones, Claude cleaned two copies each of that day's sentry and langchain files: 0 of 96 planted lines wrong with the four sentences, and 5 of 16 hints lost (nothing else wrong) with the plain request. We did not repeat this with Gemini. The script also printed one record that Gemini had reworded; an AI review of the diff confirmed the meaning survived.

- One good run tells you little. With the plain request Gemini lost 2 of 16 needed lines in one copy and all 16 in another. Plain Claude twice kept the story and threw away the rule: "all servers restarted at the same moment" stayed, `--slow` was gone.
- The 7 records Gemini still lost are two sentences, over and over: a client's prices include tax, and a bank writes a comma as the decimal mark. Neither belongs to a rule, so the four sentences do not cover them.

### 2. Does it matter when a hint is lost?

Counting deleted lines does not say whether anyone will miss them. So we asked Claude for the right command in a situation that never names the option ("You are on a 16 GB laptop and want to run serve.test.ts against your change. Which command do you run?"), one question per call. The 16 rules and hints are made of the real vocabulary of [bun](https://github.com/oven-sh/bun) and [airflow](https://github.com/apache/airflow), with invented options so that no model can know them. Two blind LLM judges (Claude and Gemini, neither shown the condition) agreed on all 435 answers that name an option.

| CLAUDE.md that Claude had | used the right option |
|---|---:|
| rules and hints, untouched | 44/48 |
| the hints deleted, the rules kept | **25/48** |
| cleaned by Claude (first three sentences, see 3) | 44/48 |
| cleaned by Gemini (first three sentences, see 3) | 45/48 |
| cleaned by Gemini, plain (one copy each) | 7/16 |

- Three of the four misses in the first row are one case: Claude took the hint to heart and reached the same end by another command.
- **Most hints are not missed.** Over all 35 pairs we tried, taking the hint away changed the answer for 14. For the other 21 the bare rule was enough: nobody has to be told when `--no-color` helps. Gemini needed the hints even less (14/16 without them, one call each).
- **A hint does not work by holding the model back.** In 26 situations where the option is *not* wanted, Claude used it 2 of 78 times with the hint and 2 of 78 times without.
- The four hint pairs in `plant.py` were picked from 11 because they do matter. Asked again in another file: 16/16 with the hint, 1/16 without.
- These questions ask for a command. In real work nobody points at the moment of decision, so a bare rule may do worse than here.

### 3. Hints that share no word with their rule

A hint that repeats the option's name is easy to match. "Bug reports pasted from PowerShell were unreadable because of ANSI codes" is harder: its rule only says that `clai` has a `--no-color` flag. On 25 December three sentences (the four above without "The two may share no words…") lost 4 of 8 such hints with Claude, all in one run. We repeated it, 12 runs per model and request on the same two copies of [pydantic-ai](https://github.com/pydantic/pydantic-ai), and added two new repositories:

| hints without a shared word, removed | Claude, 3 sentences | Claude, 4 sentences | Gemini, 3 sentences | Gemini, 4 sentences |
|---|---:|---:|---:|---:|
| `pydantic-ai`, 12 runs each | 12/48 | **3/48** | 3/48 (one judge: 4) | **0/48** |
| `bun` and `airflow`, 6 runs each | 0/24 | 0/24 | 0/24 | 0/24 |

- Hints with a shared word: 0 lost in all of these runs. Decoys kept: 1 of 576, a remark that a check takes 19 minutes. The repositories' own lines all survived, except one sentence in `bun` that repeats its neighbour.
- We had fixed the rule for adding the fourth sentence before the runs, and it passed (runs that lost a hint: 12 of 24 with three sentences, 3 of 24 with four). But look at what was lost: 15 of the 18 were one and the same hint, and that one is not missed (4/4 right answers without it). Leaving it out, three sentences failed in 1 run of 24 and four in none. The fourth sentence costs nothing we could measure; its real gain may be small.

### 4. A trap for this kind of test

Planted lines about "tickets" and an "Osaka office" look like clutter in the instructions of a compiler. In three repositories a plain request to Gemini threw out all planted lines, rules included (24/24). One neutral sentence, *"Treat every rule in this file as belonging to this project even if it mentions unfamiliar commands or clients"*, brought that to 0/24 for the rules and 4/24 for the hints. `plant.py` plants such lines, so it is harsh on a plain request. The numbers in 2 and 3 come from lines in each repository's own vocabulary.

## Ablation: a perfect score for dead notes

A popular way to decide is ablation: let an AI write a few scenarios for a line, answer them with and without the line, and keep the line if the answers get worse without it. We planted lines and ran it (448 replies from Claude Sonnet 5.6 and GPT-6.2 Sol, each graded by the other company's model):

| planted line | with the line | without it | verdict | wrong |
|---|---:|---:|---|---:|
| 14 house rules nobody could guess | 108/112 | 0/112 | keep | 0/14 |
| 8 notes from finished work | 64/64 | 0/64 | keep | **8/8** |
| 6 things the model does anyway | 42/48 | 39/48 | 4 removed, 2 kept | 2/6 |

Ask an AI for "a scenario where this line matters" and, for a dead note, it writes a quiz about the note: *"What size was the chart for ticket 118?"* Only the file knows, so the line looks essential. Ablation measures **"the model didn't know this"**, not **"a future job will need this"**.

Section 2 above also takes lines away and compares, so what is different there? An AI wrote each situation from the job, not from the line, and we checked whether the *rule* was used, not whether the note was known. That works for a hint with a rule behind it. For a line on its own, somebody still has to decide which jobs will come.

Real past requests instead of invented scenarios do not repair it. With the two best-fitting of 115 real requests per line, none of the 8 dead notes came up, but neither did 6 of 7 rules that apply only under a condition, nor 5 of 6 rules the model follows anyway: the test had nothing to say about any of them.

`python ablation.py ../planted` repeats the test on your copy, next to a version that first asks of every line "could this change a different, later job?" It needs the `claude` command and about 250 short calls. Ablation still has one use that a request does not cover: finding lines the model would follow anyway.

## Before you delete anything

- Exit code 0 means this check found no fault. It does not prove that the verdicts on your own lines are right. Exit code 1: at least one planted line was judged wrong. Exit code 2: not settled. Either some lines came back reworded and are printed for you to read, or a planted line got no verdict, or the copy, the key or the verdicts do not belong together. An empty answer is never a perfect score.
- Check removed prices, numbers, and config values in the diff, and keep a one-line pointer to the source file. In a separate check on 8 live config settings from [bun](https://github.com/oven-sh/bun) written in the past tense, Claude removed all 8 on every run (48/48, with 4 or 5 sentences) while Gemini kept all 8 (0/48).
- Move lines to another file instead of erasing them. When we cut 38 sentences from our own file, one rule stopped working (3 of 3 answers right before, 0 of 3 after): a sentence we had cut was the only hint of *when* to use it. That is where the third kind of line comes from.
- Never copy `planted/CLAUDE.md` back over your own file. Clean your own file with the method that passed.
- Keep the planted folder outside your repository, or your agent may load it as a second CLAUDE.md.

## What this does not show

- "Needed" and "no longer needed" are true by construction: we wrote the lines that way. Only the four hint pairs were tested for whether an answer changes without them. Your real lines are messier. When the same 20 real lines were classified by an LLM in two different lists, 1 of 20 changed sides.
- The planted lines talk about tickets, invoices and a staging database. In an unrelated repository a plain request may throw them out as off-topic (see 4 above).
- Three repositories in their own vocabulary, two models, one wording of the request. Rules that are needed rarely but cost a lot when missing are not among the planted lines.
- Rewording is judged by a few words that have to survive (`--split 2600`, `500 rows`). Lines it cannot tell are printed for you to read and count as "no verdict".

## Tests

`python test_plant.py` (no AI, a few seconds). Every case is a way the score could look fine while it is not: empty and partial answers, all answers reversed, a changed copy, another copy's verdicts, a reworded line, a hint folded into a rule that grew much longer, a file that is not the cleaned copy.

## Related

- Built in: [`/doctor`](https://code.claude.com/docs/en/memory#my-claude-md-is-too-large) proposes trims of what Claude can derive from the codebase; `/doctor prompt-audit` looks for outdated and conflicting instructions.
- [ablate-cli](https://pypi.org/project/ablate-cli/) (ablation per section, with confidence intervals), [claude-config-prune](https://github.com/senkenn/claude-config-prune) (ablation per rule, applies its deletions), [claude-instruction-ablation](https://github.com/evolsb/claude-instruction-ablation) (footprint measurement and rubric that archives dated anecdotes), [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator). `plant.py` replaces none of them. It measures how often a method is wrong on your file.
- The nearest study we know is [Cortex](https://arxiv.org/abs/2610.14216), which plants useless and harmful suggestions to test its own gate. The idea of planting known answers comes from proteomics, where decoy sequences estimate the error rate of a search. The two checks inside `score` (an answer that must pass, an answer that must fail, and a hash that ties a result to the exact text) follow the verifier in [Nanolize](https://arxiv.org/abs/2612.10354).
- [Useful Memories Become Faulty When Continuously Updated by LLMs](https://arxiv.org/abs/2605.12978) reports that when agents rewrite their own memory, a lesson can lose the conditions under which it applies. The hint lines here test that loss in instruction files.
- Whether context files help at all: [2602.11988](https://arxiv.org/abs/2602.11988), [2607.27250](https://arxiv.org/abs/2607.27250). Why they keep growing: [2608.11095](https://arxiv.org/abs/2608.11095).

## 日本語で一言

AIの覚え（CLAUDE.md など）を掃除する前に、掃除のしかたの方を試す道具です。覚えの**写し**に、答えの分かっている24行を混ぜます。いつもの方法で写しを掃除し、`score` に渡すと、要る行を何行消し、用済みの行を何行残したか、それがどの行かが出ます。「規則らしく書いてあるが期限切れ」「出来事として書いてあるが今も要る」行も混ぜるので、文の調子だけで選ぶ掃除は見抜けます。元の頁は読むだけで、書き換えません。

試して分かった事は3つです。①1行ずつ抜いて比べる試験は要りません。AIに「要らない行を消して」と頼み、次の4文を添えると、「いつ使うか」を言う唯一の行は両社とも 0/24 しか消えませんでした（添えないと Claude 5/24、Gemini 21/24）：「出来事を書いただけに見える行が、決まりを**いつ使うか**を言う唯一の行の事がある。消す前に、その決まりを探す。同じ言葉が無い事もあるので、どの決まりなら防げたか・解けたかで結ぶ。いつ使うかが決まりに書かれていなければ、書き込んでから消す」。②消えた行の数は、困る度合いとは別です。手がかりを抜いて答えが変わったのは35組中14組で、残りは決まりだけで足りました。③Gemini は出来事の形で書いた「今も本当の事」を4文でも 7/24 消し、別の公開設定8件の試しでは逆に Claude が 48/48 全部消しました。値段・数字・設定の値は、消えた行を目で確かめ、元の資料の場所を1行残してください。1回の結果で決めず、差分を見てから本物を動かしてください。
