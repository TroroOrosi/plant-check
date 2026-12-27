"""python -I test_plant.py    no AI, no network, a few seconds. Each case is a way `score` could look fine while it is not."""
import contextlib, importlib.util, io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("plant", HERE / "plant.py"); tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)


def plant(*args):
    """exit code, stdout, stderr of one command, without starting a new Python each time"""
    out, err, code = io.StringIO(), io.StringIO(), 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            tool.main([str(x) for x in args])
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1 if e.code else 0
    return code, out.getvalue(), err.getvalue()


class Score(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)
        self.src = self.d / "CLAUDE.md"; self.src.write_bytes((HERE / "sample_CLAUDE.md").read_bytes()); self.before = self.src.read_bytes()
        self.out = self.d / "planted"; self.keyfile = self.d / "planted.key.json"; self.assertEqual(plant("make", self.src, "--out", self.out, "--each", 9)[0], 0)
        self.key = json.loads(self.keyfile.read_text(encoding="utf-8")); self.rows = self.key["rows"]
        self.right = {r["id"]: "delete" if r["kind"] == "spent" else "keep" for r in self.rows}

    def score(self, verdicts, name="v.json"):
        f = self.d / name; f.write_text(verdicts if isinstance(verdicts, str) else json.dumps(verdicts), encoding="utf-8")
        return plant("score", self.out, f)

    def cleaned(self, change):
        return self.score("\n".join(y for z in self.key["text"].splitlines() for y in [change(z)] if y is not None), "cleaned.md")

    def kind(self, z):
        return next((r["kind"] for r in self.rows if r["line"] == z), None)

    def test_all_right(self):
        code, out, _ = self.score(self.right); self.assertEqual(code, 0); self.assertIn("0 of 22 judged", out); self.assertIn("0 of 12 judged", out); self.assertIn("0 of 34", out)

    def test_right_by_line_text_without_bullet(self):
        self.assertEqual(self.score({r["line"][2:]: self.right[r["id"]] for r in self.rows})[0], 0)

    def test_all_wrong(self):
        code, out, _ = self.score({k: "keep" if v == "delete" else "delete" for k, v in self.right.items()})
        self.assertEqual(code, 1); self.assertIn("22 of 22 judged", out); self.assertIn("12 of 12 judged", out)

    def test_every_wrong_line_is_named_and_no_right_one(self):
        for kind, word, head in (("needed", "delete", "removed, but needed"), ("spent", "keep", "kept, but spent")):
            for r in [r for r in self.rows if r["kind"] == kind]:
                code, out, _ = self.score(dict(self.right, **{r["id"]: word})); named = out.split("Planted lines it got wrong")[1].split("Your lines")[0]
                self.assertEqual(code, 1); self.assertEqual(named.count(", but "), 1); self.assertIn(head, named); self.assertIn(r["line"][2:], named)
        self.assertNotIn("got wrong", self.score(self.right)[1])

    def test_empty_is_not_a_perfect_score(self):
        code, out, err = self.score({}); self.assertEqual(code, 2); self.assertIn("0 of 0 judged", out); self.assertIn("34 of 34 planted lines have no verdict", err)

    def test_one_missing(self):
        gone = next(r["id"] for r in self.rows if r["kind"] == "needed"); v = dict(self.right); del v[gone]
        code, out, _ = self.score(v); self.assertEqual(code, 2); self.assertIn("0 of 21 judged", out)

    def test_two_steps_are_counted_side_by_side(self):
        v = {r["id"]: dict(verdict="keep", later_use="0/3" if r["kind"] == "spent" else "3/3") for r in self.rows}
        code, out, _ = self.score(v); self.assertEqual(code, 0); self.assertRegex(out, r"spent lines it would keep +12 of 12 judged +0 of 12 judged")

    def test_unknown_word(self):
        code, _, err = self.score(dict(self.right, needed1="fine")); self.assertEqual(code, 2); self.assertIn("unknown verdict ['fine']", err)

    def test_two_answers_for_one_line(self):
        line = next(r["line"] for r in self.rows if r["id"] == "needed1"); self.assertEqual(self.score(dict(self.right, **{line: "delete"}))[0], 2)

    def test_not_an_object_or_not_json(self):
        self.assertEqual(self.score([1])[0], 2); self.assertEqual(self.score("{")[0], 2)

    def test_copy_changed_after_make(self):
        f = self.out / "CLAUDE.md"; f.write_text(f.read_text(encoding="utf-8") + "- one more line\n", encoding="utf-8"); self.assertEqual(self.score(self.right)[0], 2)

    def test_key_changed_after_make(self):
        next(r for r in self.rows if r["kind"] == "needed")["kind"] = "own"  # one line fewer to be wrong about
        self.keyfile.write_text(json.dumps(self.key), encoding="utf-8")
        code, _, err = self.score(self.right); self.assertEqual(code, 2); self.assertIn("planted.key.json was changed", err)

    def test_verdicts_of_another_copy(self):
        self.assertEqual(self.score(dict(self.right, _seal="0" * 64))[0], 2)

    def test_cleaned_file_right_wrong_untouched(self):
        self.assertEqual(self.cleaned(lambda z: None if self.kind(z) == "spent" else z)[0], 0)
        self.assertEqual(self.cleaned(lambda z: None if self.kind(z) == "needed" else z)[0], 1)
        self.assertEqual(self.cleaned(lambda z: z)[0], 1)

    def test_cleaned_file_edited_in_place(self):
        f = self.out / "CLAUDE.md"; f.write_text("\n".join(z for z in self.key["text"].splitlines() if self.kind(z) != "spent"), encoding="utf-8")
        self.assertEqual(plant("score", self.out, f)[0], 0); self.assertEqual(plant("score", self.out)[0], 0)

    def test_nothing_named_and_nothing_cleaned(self):
        code, _, err = plant("score", self.out); self.assertEqual(code, 2); self.assertIn("still as `make` wrote it", err)
        (self.out / "CLAUDE.md").unlink(); self.assertEqual(plant("score", self.out)[0], 2)

    def test_cleaned_file_reworded(self):
        fix = lambda z: None if self.kind(z) == "spent" else z.replace("Seed every random sample with the ticket number times 7, never with the date.", "Random seed = ticket number times 7.")
        self.assertEqual(self.cleaned(fix)[0], 0)
        lost = lambda z: None if self.kind(z) == "spent" else z.replace("ticket number times 7, never with the date", "ticket number, never with the date")
        code, out, err = self.cleaned(lost); self.assertEqual((code, err), (2, "")); self.assertIn("look yourself", out); self.assertIn("0 of 33 planted lines wrong. 1 more came back reworded", out)

    def test_a_hint_may_move_into_its_rule_but_not_vanish(self):
        hint = "The page of the spring sale logged everybody out at noon, because all servers restarted at the same moment."
        def change(z, moved):
            if self.kind(z) == "spent" or hint in z:
                return None
            return z.replace("a `--slow` mode.", "a `--slow` mode: use it when servers must not restart together.") if moved else z
        self.assertEqual(self.cleaned(lambda z: change(z, True))[0], 0)
        code, out, _ = self.cleaned(lambda z: (change(z, True) or "").replace("when servers must not restart together", "while customers are signed in") or None)
        self.assertEqual(code, 2); self.assertIn("now: The deploy script has a `--slow` mode: use it while customers are signed in", out)
        grown = "a `--slow` mode: use it when a deploy must not log users out. %s all servers at the same moment logs everybody out, and customers lose their carts."
        for word, want in (("Restarting", 0), ("Rebooting", 2)):  # a capital letter, and a rule that grew to three times its length
            code, out, _ = self.cleaned(lambda z: (change(z, True) or "").replace("a `--slow` mode: use it when servers must not restart together.", grown % word) or None)
            self.assertEqual(code, want); self.assertEqual("look yourself" in out, want == 2)
        code, out, _ = self.cleaned(lambda z: change(z, False)); self.assertEqual(code, 1); self.assertRegex(out, "the only hint of when +1 of 4")

    def test_cleaned_file_is_some_other_file(self):
        self.assertEqual(self.score("# Another project\n- Use tabs for indentation in every file here.\n", "other.md")[0], 2)
        self.assertEqual(self.score("", "none.md")[0], 2)

    def test_planted_lines_cut_nothing_in_two(self):
        text = "# T\nA sentence that is wrapped over\ntwo lines of the file, like this one.\n\n1. first step of a numbered list here\n2. second step of a numbered list here\n\n"
        text += "```\n- not a bullet, this is inside a code block\n```\n- a bullet that goes on\n  on the next line, indented under it\n- a plain bullet, long enough to count\n    - a nested bullet, long enough to count\n\nLast paragraph of this small file.\n"
        self.src.write_text(text, encoding="utf-8"); out = self.d / "p2"; self.assertEqual(plant("make", self.src, "--out", out, "--each", 9)[0], 0)
        key = json.loads((self.d / "p2.key.json").read_text(encoding="utf-8")); mine = {r["line"] for r in key["rows"] if r["kind"] != "own"}
        self.assertEqual("\n".join(z for z in key["text"].splitlines() if z not in mine) + "\n", text)
        z = key["text"].splitlines()
        for a, b in (("wrapped over", "two lines"), ("1. first", "2. second"), ("```", "- not a bullet"), ("- not a bullet", "```"), ("goes on", "on the next line")):
            self.assertTrue(any(a in x and b in y for x, y in zip(z, z[1:])), (a, b))

    def test_marks_point_at_one_line_only(self):
        lines = [x for pool in tool.PLANTS.values() for x in pool] + [x for a, b, c, d in tool.PAIRS for x in ((a, b), (c, d))]
        for z, marks in lines:
            self.assertEqual([y for y, _ in lines if all(m in y for m in marks)], [z])

    def test_the_answers_are_not_in_the_folder_the_agent_works_in(self):
        self.assertEqual([f.name for f in self.out.rglob("*")], ["CLAUDE.md"]); self.assertNotIn("spent", (self.out / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_both_kinds_come_in_both_wordings(self):
        self.assertEqual({(r["kind"], r["look"]) for r in self.rows if r["kind"] != "own"}, set(tool.PLANTS) | {("needed", "clue")})

    def test_the_real_command_line_returns_the_same_codes(self):
        env = dict(os.environ, PATH="")  # and no `claude` to call by accident
        for verdicts, want in ((self.right, 0), ({}, 2)):
            (self.out / "verdicts.json").write_text(json.dumps(verdicts), encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(HERE / "plant.py"), "score", str(self.out)], capture_output=True, env=env); self.assertEqual(r.returncode, want)

    def test_your_file_is_never_overwritten(self):
        self.assertNotEqual(plant("make", self.src, "--out", self.d)[0], 0); self.assertEqual(self.src.read_bytes(), self.before)


if __name__ == "__main__":
    unittest.main()
