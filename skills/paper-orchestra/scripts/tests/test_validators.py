"""Tests for PaperOrchestra validators. Run: python -m unittest discover -s scripts/tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
SKILL_DIR = SCRIPTS.parent


def _find_example():
    """Locate the worked example in repo layout or standalone-skill layout."""
    candidates = [SKILL_DIR / "examples" / "ketchupnet-mini"]  # bundled layout
    if len(SKILL_DIR.parents) > 2:  # repo layout (.github/skills/<name>)
        candidates.insert(0, SKILL_DIR.parents[2] / "examples" / "ketchupnet-mini")
    for cand in candidates:
        if (cand / "outline.json").exists() and (cand / "latex_writeup/paper.tex").exists():
            return cand
    return None


EXAMPLE = _find_example()
OUTLINE_FIXTURE = SKILL_DIR / "assets" / "example-outline.json"


def run(script, *argv):
    proc = subprocess.run([sys.executable, str(SCRIPTS / script), *argv],
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


@unittest.skipUnless(EXAMPLE is not None,
                     "worked example not bundled in this layout (repo checkout has it)")
class TestExampleProject(unittest.TestCase):
    def test_good_outline_passes(self):
        code, out = run("validate_outline.py", str(EXAMPLE / "outline.json"),
                        "--materials", f"{EXAMPLE}/raw_materials/idea.md,{EXAMPLE}/raw_materials/experimental_log.md")
        self.assertEqual(code, 0, out)

    def test_good_citations_pass(self):
        code, out = run("validate_citations.py", "--tex", str(EXAMPLE / "latex_writeup/paper.tex"),
                        "--map", str(EXAMPLE / "literature_agent_output/citation_map.json"),
                        "--bib", str(EXAMPLE / "latex_writeup/references.bib"))
        self.assertEqual(code, 0, out)

    def test_good_numbers_pass(self):
        code, out = run("check_numbers.py", "--tex", str(EXAMPLE / "latex_writeup/paper.tex"),
                        "--log", str(EXAMPLE / "raw_materials/experimental_log.md"),
                        "--derived", str(EXAMPLE / "derived_claims.json"))
        self.assertEqual(code, 0, out)

    def test_good_latex_passes(self):
        code, out = run("validate_latex.py", "--tex", str(EXAMPLE / "latex_writeup/paper.tex"), "--anonymous")
        self.assertEqual(code, 0, out)

    def test_bad_citations_fail(self):
        code, out = run("validate_citations.py", "--tex", str(EXAMPLE / "latex_writeup/paper_bad.tex"),
                        "--map", str(EXAMPLE / "literature_agent_output/citation_map.json"),
                        "--bib", str(EXAMPLE / "latex_writeup/references.bib"))
        self.assertEqual(code, 1)
        self.assertIn("DeepTaste2025", out)

    def test_bad_numbers_fail(self):
        code, out = run("check_numbers.py", "--tex", str(EXAMPLE / "latex_writeup/paper_bad.tex"),
                        "--log", str(EXAMPLE / "raw_materials/experimental_log.md"))
        self.assertEqual(code, 1)
        self.assertIn("untraced number '12'", out)
        self.assertIn("99.9%", out)

    def test_bad_latex_fails(self):
        code, out = run("validate_latex.py", "--tex", str(EXAMPLE / "latex_writeup/paper_bad.tex"), "--anonymous")
        self.assertEqual(code, 1)
        for marker in ("cleverref", "mismatch", "placeholder", "anonymity leak"):
            self.assertIn(marker, out)


class TestOutlineEdgeCases(unittest.TestCase):
    def _outline(self, tmp, mutate):
        data = json.loads(OUTLINE_FIXTURE.read_text())
        mutate(data)
        path = Path(tmp) / "outline.json"
        path.write_text(json.dumps(data))
        return run("validate_outline.py", str(path))

    def test_orphan_subsection_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            def mutate(d):
                d["section_plan"][0]["subsections"] = [
                    {"subsection_title": "Only child", "content_points": ["Point"]}]
            code, out = self._outline(tmp, mutate)
            self.assertEqual(code, 1)
            self.assertIn("orphan", out)

    def test_bad_aspect_ratio_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            def mutate(d):
                d["plotting_plan"][0]["aspect_ratio"] = "7:3"
            code, out = self._outline(tmp, mutate)
            self.assertEqual(code, 1)
            self.assertIn("aspect_ratio", out)

    def test_figure_id_with_word_figure_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            def mutate(d):
                d["plotting_plan"][0]["figure_id"] = "fig_Figure_one"
            code, _ = self._outline(tmp, mutate)
            self.assertEqual(code, 1)


class TestNumbersEdgeCases(unittest.TestCase):
    def test_percent_fraction_needs_derivation(self):
        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "p.tex"
            tex.write_text(r"Accuracy reached 42\% overall.")
            log = Path(tmp) / "log.md"
            log.write_text("Accuracy 0.42 overall.")
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log))
            self.assertEqual(code, 1, out)
            derived = Path(tmp) / "derived.json"
            derived.write_text(json.dumps([{
                "id": "acc_pct", "value": 42, "unit": "%",
                "formula": "0.42 * 100", "inputs": {"acc": 0.42}}]))
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log),
                            "--derived", str(derived))
            self.assertEqual(code, 0, out)

    def test_citation_years_not_counted_as_claims(self):
        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "p.tex"
            tex.write_text(r"Prior work \cite{Smith2020Sensory} and \cref{sec:intro} in Section~\ref{sec:intro}.")
            log = Path(tmp) / "log.md"
            log.write_text("No numbers here.")
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log))
            self.assertEqual(code, 0, out)


class TestCitationsEdgeCases(unittest.TestCase):
    def test_unverified_citation_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmap = {"X2024": {"title": "Some paper", "authors": ["X"], "year": 2024, "status": "candidate"}}
            (Path(tmp) / "map.json").write_text(json.dumps(cmap))
            (Path(tmp) / "refs.bib").write_text("@article{X2024, title={Some paper}, year={2024}}")
            (Path(tmp) / "p.tex").write_text(r"Text \cite{X2024}.")
            code, out = run("validate_citations.py", "--tex", str(Path(tmp) / "p.tex"),
                            "--map", str(Path(tmp) / "map.json"), "--bib", str(Path(tmp) / "refs.bib"))
            self.assertEqual(code, 1)
            self.assertIn("not verified", out)


class TestSecretScan(unittest.TestCase):
    def test_detects_key_without_printing_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret = "sk-" + "A" * 24
            (Path(tmp) / "leak.txt").write_text(f"key = {secret}")
            code, out = run("secret_scan.py", tmp)
            self.assertEqual(code, 1)
            self.assertNotIn(secret, out)

    def test_code_token_assignment_is_not_a_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "code.py").write_text("token = m.strip().strip('.,;:')\n")
            code, out = run("secret_scan.py", tmp)
            self.assertEqual(code, 0, out)

    def test_env_assignment_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".env").write_text("API_" + "KEY=abcd1234efgh5678\n")
            code, out = run("secret_scan.py", tmp)
            self.assertEqual(code, 1)
            self.assertNotIn("abcd1234efgh5678", out)


class TestTrivialNumbers(unittest.TestCase):
    def test_small_int_claim_must_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "p.tex"
            tex.write_text(r"We compare against 3 baselines.")
            log = Path(tmp) / "log.md"
            log.write_text("One baseline was run.")
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log))
            self.assertEqual(code, 1, out)

    def test_numbering_context_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "p.tex"
            tex.write_text(r"As shown in Figure 2 and Table 3, results hold.")
            log = Path(tmp) / "log.md"
            log.write_text("Results hold.")
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log))
            self.assertEqual(code, 0, out)


class TestBiblatexCitations(unittest.TestCase):
    def _project(self, tmp, tex_text):
        cmap = {"Real2024": {"title": "Real paper", "authors": ["R"], "year": 2024,
                             "status": "verified", "priority": "P1"}}
        (Path(tmp) / "map.json").write_text(json.dumps(cmap))
        (Path(tmp) / "refs.bib").write_text("@article{Real2024, title={Real paper}, year={2024}}")
        (Path(tmp) / "p.tex").write_text(tex_text)
        return run("validate_citations.py", "--tex", str(Path(tmp) / "p.tex"),
                   "--map", str(Path(tmp) / "map.json"), "--bib", str(Path(tmp) / "refs.bib"))

    def test_parencite_fake_key_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._project(tmp, r"Text \parencite{Fake2025}.")
            self.assertEqual(code, 1)
            self.assertIn("Fake2025", out)

    def test_citep_multi_bracket_extracted(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._project(tmp, r"Text \citep[see][p. 5]{Real2024}.")
            self.assertEqual(code, 0, out)

    def test_textcite_real_key_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._project(tmp, r"\textcite{Real2024} showed this.")
            self.assertEqual(code, 0, out)

    def test_string_year_cutoff_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmap = {"Future2026": {"title": "F", "authors": ["F"], "year": "2026",
                                   "status": "verified", "priority": "P1"}}
            (Path(tmp) / "map.json").write_text(json.dumps(cmap))
            (Path(tmp) / "refs.bib").write_text("@article{Future2026, title={F}, year={2026}}")
            (Path(tmp) / "p.tex").write_text(r"Text \cite{Future2026}.")
            code, out = run("validate_citations.py", "--tex", str(Path(tmp) / "p.tex"),
                            "--map", str(Path(tmp) / "map.json"), "--bib", str(Path(tmp) / "refs.bib"),
                            "--cutoff", "2025-06")
            self.assertEqual(code, 1)
            self.assertIn("after cutoff", out)

    def test_p0_candidate_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmap = {"Must2024": {"title": "M", "authors": ["M"], "year": 2024,
                                 "status": "candidate", "priority": "P0"}}
            (Path(tmp) / "map.json").write_text(json.dumps(cmap))
            (Path(tmp) / "refs.bib").write_text("@article{Must2024, title={M}, year={2024}}")
            (Path(tmp) / "p.tex").write_text(r"No cites here.")
            code, out = run("validate_citations.py", "--tex", str(Path(tmp) / "p.tex"),
                            "--map", str(Path(tmp) / "map.json"), "--bib", str(Path(tmp) / "refs.bib"))
            self.assertEqual(code, 1)
            self.assertIn("P0", out)


class TestDerivedVerification(unittest.TestCase):
    def _run(self, tmp, derived):
        tex = Path(tmp) / "p.tex"
        tex.write_text(r"Accuracy reached 99.9\% overall.")
        log = Path(tmp) / "log.md"
        log.write_text("Baseline accuracy 0.55, ours 0.42.")
        dpath = Path(tmp) / "derived.json"
        dpath.write_text(json.dumps(derived))
        return run("check_numbers.py", "--tex", str(tex), "--log", str(log),
                   "--derived", str(dpath))

    def test_asserted_formula_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(tmp, [{"id": "x", "value": 99.9, "unit": "%",
                                         "formula": "trust me", "inputs": {}}])
            self.assertEqual(code, 1)

    def test_wrong_formula_result_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(tmp, [{"id": "x", "value": 99.9, "unit": "%",
                                         "formula": "(0.55 - 0.42) / 0.55 * 100",
                                         "inputs": {"a": 0.55, "b": 0.42}}])
            self.assertEqual(code, 1)
            self.assertIn("evaluates to", out)

    def test_untraced_input_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(tmp, [{"id": "x", "value": 99.9, "unit": "%",
                                         "formula": "a * 100", "inputs": {"a": 0.999}}])
            self.assertEqual(code, 1)
            self.assertIn("not traced", out)

    def test_attributed_requires_actual_cite(self):
        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "p.tex"
            tex.write_text(r"Previous work reported 77.7\% accuracy.")
            log = Path(tmp) / "log.md"
            log.write_text("Our accuracy 0.42.")
            cmap = {"Old2020": {"title": "Old", "authors": ["O"], "year": 2020,
                                "status": "verified", "abstract": "Accuracy 77.7% reported."}}
            (Path(tmp) / "map.json").write_text(json.dumps(cmap))
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log),
                            "--map", str(Path(tmp) / "map.json"))
            self.assertEqual(code, 1, out)
            tex.write_text(r"Previous work \cite{Old2020} reported 77.7\% accuracy.")
            code, out = run("check_numbers.py", "--tex", str(tex), "--log", str(log),
                            "--map", str(Path(tmp) / "map.json"))
            self.assertEqual(code, 0, out)


class TestNumberExtractionEdges(unittest.TestCase):
    def _run(self, tmp, tex_text, log_text):
        tex = Path(tmp) / "p.tex"
        tex.write_text(tex_text)
        log = Path(tmp) / "log.md"
        log.write_text(log_text)
        return run("check_numbers.py", "--tex", str(tex), "--log", str(log))

    def test_leading_dot_decimal_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = self._run(tmp, r"Error was .5 overall.", "Error 0.42.")
            self.assertEqual(code, 1)

    def test_range_is_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(tmp, r"MAE ranged 0.4--0.5 across folds.",
                                  "MAE 0.4 and 0.5 in folds.")
            self.assertEqual(code, 0, out)

    def test_scientific_notation(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(tmp, r"Learning rate 1e-3 was used.",
                                  "Learning rate 0.001.")
            self.assertEqual(code, 0, out)

    def test_log_date_does_not_trace_claims(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = self._run(tmp, r"We used 18 samples and 12 folds.",
                                "Run date: 2026-12-18. Samples collected.")
            self.assertEqual(code, 1)

    def test_trivial_needs_adjacent_numbering_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = self._run(tmp, r"Figure shows gains over 3 baselines.",
                                "Gains observed.")
            self.assertEqual(code, 1)


class TestLatexHardening(unittest.TestCase):
    def _run(self, tmp, tex_text, *extra):
        tex = Path(tmp) / "p.tex"
        tex.write_text(tex_text)
        return run("validate_latex.py", "--tex", str(tex), *extra)

    def test_comment_begin_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(tmp, "\\documentclass{article}\n% \\begin{figure}\n\\begin{document}\nHi\n\\end{document}\n")
            self.assertEqual(code, 0, out)

    def test_institution_and_orcid_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self._run(
                tmp,
                "\\documentclass{article}\n\\begin{document}\n\\institution{Real University}\nORCID 0000-0002-1825-0097\n\\end{document}\n",
                "--anonymous")
            self.assertEqual(code, 1)
            self.assertIn("anonymity leak", out)

    def test_page_limit_fails_when_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "p.pdf"
            pdf.write_bytes(b"%PDF " + b"/Type /Page " * 15)
            tex = Path(tmp) / "p.tex"
            tex.write_text("\\documentclass{article}\n\\begin{document}\nHi\n\\end{document}\n")
            code, out = run("validate_latex.py", "--tex", str(tex),
                            "--pdf", str(pdf), "--page-limit", "8")
            self.assertEqual(code, 1)
            self.assertIn("over the 8-page limit", out)


class TestScaffoldAndEvaluate(unittest.TestCase):
    def test_scaffold_force_backs_up_user_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            code, out = run("scaffold.py", "--project", str(proj), "--venue", "journal-article")
            self.assertEqual(code, 0, out)
            log = proj / "raw_materials" / "experimental_log.md"
            log.write_text("MY REAL RESULTS 0.42")
            code, out = run("scaffold.py", "--project", str(proj), "--venue", "journal-article", "--force")
            self.assertEqual(code, 0, out)
            backups = list((proj / "raw_materials").glob("experimental_log.md.backup-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(), "MY REAL RESULTS 0.42")

    def test_evaluate_missing_project_clean_error(self):
        code, out = run("evaluate.py", "--project", "/tmp/po-does-not-exist-xyz")
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", out)

    def test_evaluate_broken_latex_grades_f(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            (proj / "latex_writeup").mkdir(parents=True)
            (proj / "raw_materials").mkdir()
            (proj / "latex_writeup" / "paper.tex").write_text(
                "\\documentclass{article}\n\\begin{document}\nTODO fix this\n\\end{document}\n")
            (proj / "raw_materials" / "experimental_log.md").write_text("MAE 0.42")
            code, out = run("evaluate.py", "--project", str(proj), "--json")
            card = json.loads((proj / "scorecard.json").read_text())
            self.assertEqual(card["grade"], "F")

    def test_secret_scan_reports_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.txt"
            big.write_text("x" * 2_100_000)
            code, out = run("secret_scan.py", tmp)
            self.assertEqual(code, 0, out)
            self.assertIn("skipped oversized", out)


if __name__ == "__main__":
    unittest.main()
