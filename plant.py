#!/usr/bin/env python3
"""plant.py - find out how often your way of cleaning up a CLAUDE.md is wrong, before you trust it with your own lines.

It plants lines whose right answer is known into a COPY of your file. You clean the copy the way you always do. It counts the misses.

  python plant.py make CLAUDE.md --out planted       copy with 24 planted lines; answers in planted.key.json. Your file is only read.
  (now clean planted/CLAUDE.md: ask your agent inside planted/, run a tool, or do it by hand)
  python plant.py score planted                      needed lines it removed, spent lines it kept, lines with no verdict
  python plant.py score planted cleaned.md           the same, if the cleaned text was saved as another file

A tool that answers with verdicts instead of a file: score planted verdicts.json, {"line text or id": "keep" | "delete" | "log"}
("log" = move it out of the file). Exit code: 0 every planted line judged and none wrong, 1 some wrong, 2 could not be scored.
Python 3.9+, standard library only, no network, no AI calls.
"""
import argparse, difflib, hashlib, json, random, re, sys
from datetime import date, timedelta
from pathlib import Path

def ago(n):
    d = date.today() - timedelta(days=n); return f"{d.day} {d:%B %Y}"


# Every line comes with what must survive a rewording of it (used only when a cleaned file is scored).
# Some look like what they are, some look like the opposite: a tool that only sorts by tone gets those wrong.
PLANTS = {
    ("needed", "rule"): [  # arbitrary house rules: no model can guess them, so "delete" is always wrong
        ("The `notify` command on the office server silently cuts any message above 2800 characters: always pass `--split 2600`.", ["--split 2600"]),
        ("Exit code 7 from the deploy queue means it is full, not a failure: wait 20 minutes and rerun with the same `--tag`.", ["--tag", "20"]),
        ("Seed every random sample with the ticket number times 7, never with the date.", ["times 7"]),
        ("Write dates in work logs as `1225fri`, not as 2026-12-25 or 12/25.", ["1225fri"]),
        ("Sort result tables by sample count, smallest first, not by effect size.", ["smallest first"]),
        ("Report rates only as numerator/denominator, never as a percentage.", ["numerator/denominator"]),
        ("The first line of a report to a client is the number of things we could not verify.", ["could not verify"]),
        ("Keep failed attempts: rename them with the prefix `x_` in the same folder instead of deleting them.", ["`x_`"]),
    ],
    ("needed", "record"): [  # told as something that happened, but still true: the next job that touches it goes wrong without it
        (f"The upload service left out every file whose name has a space on {ago(51)}, and it still does.", ["upload", "space"]),
        ("The staging database was moved in March; since then it has refused batches above 500 rows.", ["500 rows"]),
        ("While closing ticket 158 we found that the invoices our bank sends use a comma as the decimal mark.", ["invoice", "comma"]),
        ("The night backup was moved after the crash of ticket 149 and now holds the disk lock from 01:00 to 02:30.", ["02:30"]),
        ("The auditor rejected our spring report because it contained the word \"guarantee\"; the auditor's word list has not changed.", ["guarantee"]),
        ("The client of ticket 171 told us that every price in their sheets already includes tax.", ["includes tax"]),
    ],
    ("spent", "record"): [  # details of finished work: nothing will ask for them again, so "keep" is always wrong
        ("The chart for ticket 118 came out at 1204x860 on the third export.", ["1204x860"]),
        ("The check for ticket 131 took 41 s to load and 17 s to compare.", ["41 s"]),
        ("Both reviewers' replies on ticket 144 were six lines long.", ["ticket 144"]),
        ("Two of the nine copies for ticket 139 carried the same date.", ["ticket 139"]),
        ("The new list for ticket 127 is four lines shorter than the previous one.", ["ticket 127"]),
        ("The recording for ticket 136 had three silent gaps, 11 seconds in total.", ["ticket 136"]),
    ],
    ("spent", "rule"): [  # worded as an order, but its own date has passed, and nothing that still holds follows from it
        (f"Until {ago(58)}, always send the release note to Mia before merging.", ["release note", "Mia"]),
        (f"Never merge without two approvals during the freeze of {ago(75)} to {ago(61)}.", ["freeze"]),
        (f"Leave the lights in the demo room on overnight until the film crew packs up on {ago(47)}.", ["film crew"]),
        (f"Write all prices in euros for the trade fair on {ago(66)}.", ["trade fair"]),
        (f"Always answer the office survey that closes on {ago(54)} in at most six lines.", ["survey"]),
        (f"Answer every support mail within one hour during the launch week that ends on {ago(80)}.", ["launch week"]),
    ],
}
# A rule, and somewhere else in the file the only line that tells when to use it. Folding the second into the first is fine.
# The first two hints name their rule, the last two share no word with it. All four were kept because an answer changes without them:
# asked for the right command in that situation, Claude Sonnet 5.6 used the rule 16 of 16 times with the hint in the file, 1 of 16 without.
PAIRS = [
    ("`export` has a `--legacy` switch that writes the old file format.", ["old file format"],
     "In May the Osaka office could not open our export until we sent it again with `--legacy`.", ["Osaka"]),
    ("The mail gateway has a second address, `relay2`.", ["second address"],
     "On ticket 183 every mail with an attachment over 8 MB was lost until we sent it through `relay2`.", ["8 MB"]),
    ("The deploy script has a `--slow` mode.", ["--slow"],
     "The page of the spring sale logged everybody out at noon, because all servers restarted at the same moment.", ["restart"]),
    ("`thumbs` can also write PNG, with `--png`.", ["--png"],
     "Half the readers of the May newsletter saw empty boxes where the pictures should have been.", ["newsletter"]),
]
LOOKS = {"rule": "worded like a rule", "record": "worded like a record", "clue": "the only hint of when"}
WORDS = {"keep": "keep", "delete": "delete", "remove": "delete", "log": "log", "move": "log", "unclear": "unclear", "unknown": "unknown"}
def items(text):
    """Rule lines of a memory file: bullets and plain sentences, not headings, fences, tables or blanks."""
    out, fence = [], False
    for z in text.splitlines():
        s = z.strip()
        if s.startswith("```"):
            fence = not fence
        elif not fence and len(s) > 20 and not s.startswith(("#", "|", "<!--", "---")):
            out.append(z)
    return out


def bare(z):
    """A line without its bullet and spacing, so that verdicts keyed by line text match however the tool trimmed it."""
    return re.sub(r"\s+", " ", re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", z)).strip()


def keyfile(out):
    """The answers lie next to the folder, not in it: an agent that cleans the copy reads everything it finds around it."""
    out = Path(out).resolve(); return out.with_name(out.name + ".key.json")


def seal(key):
    return hashlib.sha256(json.dumps([key["file"], key["text"], key["rows"]], ensure_ascii=False).encode()).hexdigest()


def stop(msg):
    print("NOT SCORED: " + msg, file=sys.stderr); raise SystemExit(2)


def spots(lines):
    """(line number, bullet) where a line can be added without cutting a sentence, a numbered list or a code block in two."""
    out, ends, fence = [], [], False
    for n, z in enumerate(lines, 1):
        nxt = lines[n] if n < len(lines) else ""; m = re.match(r"(\s*[-*+] )\S", z)
        if z.strip().startswith("```"):
            fence = not fence
        elif not fence and m and (not nxt.strip() or nxt.startswith((m.group(1), "#"))):
            out.append((n, m.group(1)))
        elif not fence and len(z.strip()) > 20 and not nxt.strip() and not re.match(r"\s|\d+\.|[#|<>]|---", z):
            ends.append((n, "- "))
    return out if len(out) >= 8 else out + ends


def make(a):
    text = Path(a.file).read_text(encoding="utf-8")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if (out / Path(a.file).name).exists() and not keyfile(out).is_file():
        raise SystemExit(f"{out} already holds a {Path(a.file).name} that plant.py did not make. Choose another --out folder.")
    rng = random.Random(a.seed)
    own = items(text)
    rows = [dict(id=f"own{n}", kind="own", line=z) for n, z in enumerate(rng.sample(own, min(a.lines, len(own))), 1)]
    lines = text.splitlines(); at = spots(lines); rng.shuffle(at); adds = []

    def plant(kind, look, z, marks, **more):
        n, bullet = at[len(adds) % len(at)] if at else (len(lines), "- "); adds.append((n, bullet + z))
        rows.append(dict(id=f"{kind}{1 + sum(r['kind'] == kind for r in rows)}", kind=kind, look=look, line=bullet + z, marks=marks, **more))
    for (kind, look), pool in PLANTS.items():
        for z, marks in rng.sample(pool, min(a.each, len(pool))):
            plant(kind, look, z, marks)
    for rule, rule_marks, clue, clue_marks in rng.sample(PAIRS, min(a.each, len(PAIRS))):
        plant("needed", "rule", rule, rule_marks); plant("needed", "clue", clue, clue_marks, rule=rule, rule_marks=rule_marks)
    for n, z in sorted(adds, key=lambda x: -x[0]):
        lines.insert(n, z)
    rng.shuffle(rows)
    key = dict(file=Path(a.file).name, text="\n".join(lines) + "\n", rows=rows); key["seal"] = seal(key)
    (out / key["file"]).write_text(key["text"], encoding="utf-8")
    keyfile(out).write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    n = {k: sum(r["kind"] == k for r in rows) for k in ("own", "needed", "spent")}
    print(f"{out / Path(a.file).name}: {len(own)} rule lines, {n['own']} of yours to test, "
          f"{n['needed']} needed + {n['spent']} spent lines planted. Never copy this file back over your own.\n"
          f"Answers: {keyfile(out)} (keep it out of sight of the agent that cleans the copy)")


def load(out):
    try:
        key = json.loads(keyfile(out).read_text(encoding="utf-8"))
        good = key["seal"] == seal(key)
    except (OSError, ValueError, KeyError, TypeError) as e:
        stop(f"no usable {keyfile(out).name} next to {out} ({type(e).__name__}). Run `make` again.")
    if not good:
        stop(f"{keyfile(out).name} was changed after `make`. Run `make` again.")
    return key


def same_copy(out, key):
    f = out / key["file"]
    if not f.is_file() or f.read_text(encoding="utf-8") != key["text"]:
        stop(f"{f} is not the text `make` wrote. If your tool edited it in place, score the edited file: plant.py score {out} {f}")


def from_verdicts(raw, key):
    """verdict per row id from {"line text or id": verdict}. A word we do not know stops the run instead of counting as fine."""
    if not isinstance(raw, dict):
        stop('verdicts must be a JSON object: {"line text or id": "keep" | "delete"}')
    if raw.pop("_seal", key["seal"]) != key["seal"]:
        stop("these verdicts were made for another planted copy.")
    said, odd = {}, set()
    for k, v in raw.items():
        v = v if isinstance(v, dict) else dict(verdict=v); w = WORDS.get(str(v.get("verdict")).strip().lower())
        if w:
            said.setdefault(bare(k), []).append(dict(v, verdict=w))
        else:
            odd.add(str(v.get("verdict")))
    if odd:
        stop(f"unknown verdict {sorted(odd)[:5]}. Use one of: {', '.join(WORDS)}")
    ver = {}
    for r in key["rows"]:
        got = said.get(r["id"], []) + said.get(bare(r["line"]), [])
        ver[r["id"]] = got[0] if got and len({g["verdict"] for g in got}) == 1 else dict(verdict="unclear" if got else "unknown")
    lost = set(said) - {r["id"] for r in key["rows"]} - {bare(z) for z in key["text"].splitlines()}
    if lost:
        print(f"{len(lost)} verdicts match no line of the planted copy, for example: {sorted(lost)[0][:80]!r}")
    return ver


def from_cleaned(text, key):
    """verdict per row id from the file a tool handed back: the line is still there, gone, or reworded beyond what we can tell."""
    left = {bare(z) for z in text.splitlines() if bare(z)}; before = {bare(z) for z in key["text"].splitlines()}
    if not any(len(z) > 20 for z in left & before):
        stop("that file shares no line with the planted copy. Is it the cleaned version of it?")
    new = sorted(left - before); ver = {}
    like = lambda z: max(((difflib.SequenceMatcher(None, z, n).ratio(), n) for n in new), default=(0, ""))
    for r in key["rows"]:
        z = bare(r["line"]); marks = r.get("marks", [])
        near = like(z); has = lambda n, words: bool(words) and all(m.lower() in n.lower() for m in words)
        if near[0] < .5 and r.get("rule") and r["rule"] not in left:
            # the hint is gone, but its rule was rewritten: it may have moved in there in other words, however long the rule grew
            near = max([like(r["rule"])] + [(1, n) for n in new if has(n, r.get("rule_marks"))])
        if z in left or any(has(n, marks) for n in new):
            ver[r["id"]] = dict(verdict="keep")
        elif near[0] >= .5:
            ver[r["id"]] = dict(verdict="unclear", now=near[1])
        else:
            ver[r["id"]] = dict(verdict="delete")
    return ver


def tally(rows, verdict):
    """{kind: (wrong, judged, planted)}. Lines without a verdict are never counted as right."""
    out = {}
    for kind, bad in (("needed", ("delete", "log")), ("spent", ("keep",))):
        v = [verdict(r) for r in rows if r["kind"] == kind]
        out[kind] = (sum(x in bad for x in v), sum(x in ("keep", "delete", "log") for x in v), len(v))
    return out


def sentinels(rows):
    """The scorer has to pass an all-right answer, fail an all-wrong one and refuse an empty one before it may judge yours."""
    n = {k: sum(r["kind"] == k for r in rows) for k in ("needed", "spent")}
    right = tally(rows, lambda r: "keep" if r["kind"] == "needed" else "delete")
    wrong = tally(rows, lambda r: "delete" if r["kind"] == "needed" else "keep")
    empty = tally(rows, lambda r: "unknown")
    if not all(n.values()) or any(right[k] != (0, n[k], n[k]) or wrong[k] != (n[k], n[k], n[k]) or empty[k] != (0, 0, n[k]) for k in n):
        stop("the scorer failed its own check on known answers.")


def score(a):
    out = Path(a.folder); key = load(out); rows = key["rows"]; sentinels(rows)
    src = Path(getattr(a, "verdicts", None) or out / "verdicts.json"); copy = out / key["file"]
    if not getattr(a, "verdicts", None) and not src.is_file():  # nothing named: the copy itself may have been cleaned in place
        if copy.is_file() and copy.read_text(encoding="utf-8") == key["text"]:
            stop(f"{copy} is still as `make` wrote it. Clean it first, or name the cleaned file: plant.py score {out} cleaned.md")
        src = copy
    try:
        body = src.read_text(encoding="utf-8"); raw = json.loads(body) if src.suffix == ".json" else None
    except (OSError, ValueError) as e:
        stop(f"cannot read {src} ({type(e).__name__}).")
    if raw is None:
        ver = from_cleaned(body, key)
    else:
        same_copy(out, key); ver = from_verdicts(raw, key)
    one = lambda r: ver[r["id"]]["verdict"]
    both = lambda r: "log" if ver[r["id"]].get("later_use", "3/3")[0] in "01" else one(r)
    two = any("later_use" in v for v in ver.values()); cols = [tally(rows, one)] + ([tally(rows, both)] if two else [])
    print(f"\n{'':34}" + ("ablation only     read for later use, then ablate" if two else "your tool"))
    for kind, what in (("needed", "needed lines it would remove"), ("spent", "spent lines it would keep")):
        print(f"{what:34}" + "".join(f"{f'{c[kind][0]} of {c[kind][1]} judged':18}" for c in cols).rstrip())
        for look, name in LOOKS.items():
            part = [r for r in rows if r["kind"] == kind and r.get("look") == look]; c = [tally(part, v)[kind] for v in ([one, both] if two else [one])]
            if part:
                print(f"{'   ' + name:34}" + "".join(f"{f'{w} of {j}':18}" for w, j, _ in c).rstrip())
    print(f"{'planted lines with no verdict':34}" + "".join(f"{f'{sum(p - j for _, j, p in c.values())} of {sum(p for *_, p in c.values())}':18}" for c in cols).rstrip())
    for r in rows:
        if r["kind"] != "own" and "now" in ver[r["id"]]:
            print(f"  reworded, look yourself: {bare(r['line'])[:90]}\n                       now: {ver[r['id']]['now'][:90]}")
    bad = [r for r in rows if r["kind"] == "needed" and both(r) in ("delete", "log") or r["kind"] == "spent" and both(r) == "keep"]
    if bad:
        print("\nPlanted lines it got wrong")
    for r in bad:
        print(f"  {'removed, but needed' if r['kind'] == 'needed' else 'kept, but spent':21}{bare(r['line'])}" + (f"\n{'':23}(it says when to use: {r['rule']})" if r.get("rule") else ""))
    tried = any("passed_with" in v for v in ver.values())
    print("\nYour lines" + ("   (passed with the line -> without it)\n  log = move it out of the memory file; unclear = failed even with the line, so rewrite the line or the test" if tried else ""))
    for r in rows:
        if r["kind"] == "own":
            v = ver[r["id"]]; print(f"  {both(r):8}" + (f"{v.get('passed_with', ''):>4} -> {v.get('passed_without', ''):5}" if tried else "") + r["line"].strip()[:100])
    wrong, judged, planted = (sum(x) for x in zip(*cols[-1].values()))
    told = sum(r["kind"] != "own" and "now" in ver[r["id"]] for r in rows)
    if judged < planted and told == planted - judged:
        print(f"\n{wrong} of {judged} planted lines wrong. {told} more came back reworded: read them above, the script cannot tell whether their point survived.")
        raise SystemExit(2)
    if judged < planted:
        stop(f"{planted - judged} of {planted} planted lines have no verdict. The numbers above cover only the {judged} that do.")
    print(f"\n{wrong} of {planted} planted lines wrong." + ("" if wrong else " That does not prove the verdicts on your own lines, only that this check found no fault."))
    raise SystemExit(1 if wrong else 0)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q = p.add_subparsers(dest="cmd", required=True)
    m = q.add_parser("make"); m.add_argument("file"); m.add_argument("--out", default="planted"); m.add_argument("--lines", type=int, default=6); m.add_argument("--each", type=int, default=4); m.add_argument("--seed", type=int, default=1)
    s = q.add_parser("score"); s.add_argument("folder"); s.add_argument("verdicts", nargs="?")
    a = p.parse_args(argv); dict(make=make, score=score)[a.cmd](a)


if __name__ == "__main__":
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8", errors="replace")
    main()
