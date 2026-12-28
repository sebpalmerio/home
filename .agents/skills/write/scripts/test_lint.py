"""Unit tests for lint.py. Run: python3 -m unittest test_lint.py"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lint  # noqa: E402

LINT_PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lint.py")

CLEAN_LLD = textwrap.dedent(
    """\
    # Retry Budget for the Job Scheduler

    **Status:** Draft

    **Parent:** [Job Scheduler Overview](./scheduler-overview.md)

    ## Motivation

    The job scheduler retries a failed job up to five times per hour, as set in [the scheduler defaults](https://example.com/scheduler/defaults.go#L42). A burst of failures therefore multiplies writes to the shared queue. During the March load test, retries made up [60% of queue writes](https://example.com/reports/42). Whether the same ratio holds in other regions is unconfirmed; see [Open Questions](#open-questions).

    The remaining problem is to bound retries without starving healthy jobs.

    ## Scope

    The scheduler owns the retry budget. Workers keep their current interface.

    ### Out of Scope

    - Changes to the worker protocol.
    - Cross-region failover.
    - Billing for retried jobs.

    ## Tenets

    - **Bounded load.** Retries never exceed a fixed share of queue writes.
    - **Fail closed.** An unknown budget state blocks retries rather than allowing them.

    ## Design

    > Everything under this section is **proposed**, unless explicitly stated otherwise.

    The scheduler tracks one retry budget per queue. Two design decisions are made and justified below:

    1. The budget is a token bucket per queue.
    2. An exhausted budget defers retries instead of dropping them.

    ### Token Bucket

    Each queue gets a bucket with a capacity of `100` tokens, so a burst cannot exceed that many retries. The following table lists the initial bounds:

    | Bound | Initial Value | Rationale |
    |---|---|---|
    | Capacity | 100 | Matches the illustrative peak retry rate. |
    | Refill | 10 per second | Keeps retries under one fifth of writes. |

    The scheduler reads the bucket settings from its config file:

    ```yaml
    # RetryBudget
    capacity: 100   # MUST stay positive; you probably want 100 — TODO <div>
    refillPerSecond: 10
    ```

    A missing config file blocks retries for that queue. Other queues continue unaffected.

    ### Deferred Retries

    An exhausted budget moves the retry to a delay queue keyed by `job.id`. The delay queue is drained when tokens refill, because dropping work would hide failures.

    ## Alternatives Considered

    ### Drop Retries Under Load

    Have the scheduler drop retries when the queue is full.

    **Why It Falls Short.** This is simpler to build, but dropped retries lose work silently. That outcome breaks the fail closed tenet.

    ## Open Questions

    | Question | Why it matters | What would confirm it | Owner |
    |---|---|---|---|
    | Does the 60% retry share hold outside the test region? | Motivation sizes the budget from it. | Queue write metrics from a second region. | Author |
    """
)


def rules(findings, tier=None):
    """Return the set of rule IDs, optionally filtered by tier."""
    return {f.rule for f in findings if tier is None or f.tier == tier}


def t1(text, doc_type=None):
    return [f for f in lint.lint_text(text, doc_type=doc_type) if f.tier == "T1"]


def doc(body):
    """Wrap a body fragment in a minimal valid doc."""
    return "# Example Title\n\n## Background\n\n" + textwrap.dedent(body)


class CleanDocTest(unittest.TestCase):
    def test_clean_lld_has_no_t1(self):
        found = t1(CLEAN_LLD, "lld")
        self.assertEqual(found, [], "\n".join(lint.format_finding("clean", f) for f in found))

    def test_clean_lld_has_no_findings_at_all(self):
        found = lint.lint_text(CLEAN_LLD, doc_type="lld")
        self.assertEqual(found, [], "\n".join(lint.format_finding("clean", f) for f in found))

    def test_code_inline_code_and_urls_are_ignored(self):
        text = doc(
            """\
            The parser stores `MUST you probably — TODO <div> e.g.Foo ???` as a literal value.
            See [the spec](https://example.com/a.B/very?simply=1&x=--y) for the grammar.

            ```text
            MUST you probably — TODO <div> very easy don't
            ```
            """
        )
        self.assertEqual(t1(text), [])


class StructureTest(unittest.TestCase):
    def test_s1_h1_not_on_line_one(self):
        self.assertIn("S1", rules(t1("\n# Title\n\nText here is fine.\n")))

    def test_s1_second_h1(self):
        self.assertIn("S1", rules(t1("# Title\n\n# Another\n")))

    def test_s1_appendix_h1_allowed(self):
        self.assertNotIn("S1", rules(t1("# Title\n\n## Background\n\nA fact.\n\n# Appendix A\n\n## Details\n\nMore.\n")))

    def test_s14_level_skip(self):
        self.assertIn("S14", rules(t1("# Title\n\n### Skipped\n")))

    def test_s14_depth(self):
        self.assertIn("S14", rules(t1("# T\n\n## A\n\n### B\n\n#### C\n\n##### D\n")))

    def test_s14_option_labels_contiguous(self):
        text = "# T\n\n## Option 1: Cache\n\nText.\n\n## Option 3: Queue\n\nText.\n"
        self.assertIn("S14", rules(t1(text)))

    def test_s12_banned_heading(self):
        self.assertIn("S12", rules(t1(doc("A fact.\n\n## Summary\n\nMore.\n"))))
        self.assertIn("S12", rules(t1(doc("A fact.\n\n## Next Steps\n\nMore.\n"))))

    def test_s12_decision_summary_allowed(self):
        self.assertNotIn("S12", rules(t1(doc("A fact.\n\n## Decision Summary\n\nMore.\n"))))


class ResidueTest(unittest.TestCase):
    def test_html_comment(self):
        self.assertIn("S19", rules(t1(doc("A fact. <!-- note -->\n"))))

    def test_multiline_comment(self):
        found = t1(doc("<!--\nhidden\n-->\n\nA fact.\n"))
        self.assertIn("S19", rules(found))

    def test_splice(self):
        self.assertIn("S19", rules(t1(doc("The worker stops the job.The queue drains.\n"))))

    def test_splice_no_false_positive(self):
        text = doc("Use e.g. retries and i.e. backoff. Version 1.2.3 ships. The Node.Js runtime runs it.\n")
        self.assertNotIn("S19", rules(t1(text)))

    def test_doubled_determiner(self):
        self.assertIn("S19", rules(t1(doc("The worker reads the the queue.\n"))))

    def test_double_space(self):
        self.assertIn("S19", rules(t1(doc("The worker  reads the queue.\n"))))

    def test_trailing_hard_break_is_not_double_space(self):
        self.assertNotIn("S19", rules(t1(doc("The worker reads the queue.  \nIt then stops.\n"))))

    def test_empty_table_row_and_empty_table(self):
        text = doc("The table lists bounds:\n\n| Bound | Value |\n|---|---|\n| | |\n| Cap | 10 |\n")
        self.assertIn("S19", rules(t1(text)))
        text = doc("The table lists bounds:\n\n| Bound | Value |\n|---|---|\n")
        self.assertIn("S19", rules(t1(text)))

    def test_struck_heading(self):
        self.assertIn("S19", rules(t1(doc("A fact.\n\n## Option~~ A~~: Cache\n\nText.\n"))))

    def test_tbd_todo(self):
        self.assertIn("S19", rules(t1(doc("The owner is TBD.\n"))))
        self.assertIn("S19", rules(t1(doc("TODO add numbers.\n"))))
        self.assertIn("S19", rules(t1(doc("The value is ??? today.\n"))))


class FormatTest(unittest.TestCase):
    def test_f13_raw_html(self):
        self.assertIn("F13", rules(t1(doc("A fact.<br>Another fact.\n"))))
        self.assertIn("F13", rules(t1(doc("<div>A fact.</div>\n"))))

    def test_f13_comparison_not_html(self):
        self.assertNotIn("F13", rules(t1(doc("The limit holds when a < b and b > c.\n"))))

    def test_f6_fence_without_language(self):
        self.assertIn("F6", rules(t1(doc("The config follows:\n\n```\nkey: value\n```\n"))))

    def test_f5_nested_list(self):
        self.assertIn("F5", rules(t1(doc("The set has two items:\n\n- One item.\n  - Nested item.\n"))))

    def test_f5_flat_list_ok(self):
        self.assertNotIn("F5", rules(t1(doc("The set has two items:\n\n- One item.\n- Two item.\n"))))

    def test_f10_bare_url(self):
        self.assertIn("F10", rules(t1(doc("The spec is at https://example.com/spec today.\n"))))
        self.assertIn("F10", rules(t1(doc("The spec is at <https://example.com/spec>.\n"))))

    def test_f10_link_ok(self):
        self.assertNotIn("F10", rules(t1(doc("The [retry spec](https://example.com/spec) defines it.\n"))))

    def test_f14_sources_line(self):
        found = lint.lint_text(doc("The queue retries twice. Sources: [Queue docs](https://example.com/q).\n"))
        self.assertIn("F14", rules(found, "T2"))

    def test_f14_bracketed_citation(self):
        found = lint.lint_text(doc("The queue retries twice ([Queue docs](https://example.com/q)).\n"))
        self.assertIn("F14", rules(found, "T2"))

    def test_f14_inline_link_ok(self):
        found = lint.lint_text(doc("The queue [retries twice](https://example.com/q). See: [Queue docs](https://example.com/q).\n"))
        self.assertNotIn("F14", rules(found))

    def test_f1_emoji(self):
        self.assertIn("F1", rules(t1(doc("The rollout went well \U0001F680.\n"))))
        self.assertIn("F1", rules(t1(doc("The rollout passed ✅.\n"))))

    def test_f1_check_marks_in_table_ok(self):
        text = doc("The matrix compares options:\n\n| Capability | Cache | Queue |\n|---|---|---|\n| Retries | ✅ | ❌ |\n")
        self.assertNotIn("F1", rules(t1(text)))


class VoiceTest(unittest.TestCase):
    def test_p1(self):
        self.assertIn("P1", rules(t1(doc("The worker MUST stop.\n"))))
        self.assertNotIn("P1", rules(t1(doc("The worker must stop.\n"))))

    def test_p3(self):
        self.assertIn("P3", rules(t1(doc("The worker probably stops.\n"))))
        self.assertIn("P3", rules(t1(doc("It seems the worker stops.\n"))))
        self.assertNotIn("P3", rules(t1(doc("An unlikely race is out of scope.\n"))))

    def test_p8(self):
        self.assertIn("P8", rules(t1(doc("The worker stops. Additionally, the queue drains.\n"))))
        self.assertIn("P8", rules(t1(doc("Note that the queue drains.\n"))))
        self.assertNotIn("P8", rules(t1(doc("The queue also drains.\n"))))

    def test_p9_prose_heading_bullet(self):
        self.assertIn("P9", rules(t1(doc("Does the worker stop? It does.\n"))))
        self.assertIn("P9", rules(t1(doc("A fact.\n\n## Why Retry?\n\nText.\n"))))
        self.assertIn("P9", rules(t1(doc("The list:\n\n- Who owns it?\n"))))

    def test_p9_table_first_column_ok_other_column_flagged(self):
        ok = doc("The table answers it:\n\n| Question | Answer |\n|---|---|\n| What changes? | The budget. |\n")
        self.assertNotIn("P9", rules(t1(ok)))
        bad = doc("The table answers it:\n\n| Item | Answer |\n|---|---|\n| Budget | Is it bounded? |\n")
        self.assertIn("P9", rules(t1(bad)))

    def test_p9_quoted_text_ok(self):
        self.assertNotIn("P9", rules(t1(doc('A reviewer asked "Why not a queue?" in review.\n'))))

    def test_p10_marketing_and_contractions(self):
        self.assertIn("P10", rules(t1(doc("The design is robust.\n"))))
        self.assertIn("P10", rules(t1(doc("The worker leverages the cache.\n"))))
        self.assertIn("P10", rules(t1(doc("The worker doesn't stop.\n"))))
        self.assertIn("P10", rules(t1(doc("It's bounded.\n"))))
        self.assertNotIn("P10", rules(t1(doc("The worker's queue is bounded.\n"))))

    def test_p14_em_dash(self):
        self.assertIn("P14", rules(t1(doc("The worker stops — then drains.\n"))))
        self.assertIn("P14", rules(t1(doc("The worker stops – then drains.\n"))))

    def test_p14_allowed_places(self):
        text = "# Retry Budget — Design\n\n## Background\n\nA fact.\n\n# Appendix A — Prior Art\n\nText.\n"
        self.assertNotIn("P14", rules(t1(text)))
        table = doc("The estimate follows:\n\n| Item | Effort |\n|---|---|\n| Docs | — |\n")
        self.assertNotIn("P14", rules(t1(table)))
        self.assertNotIn("P14", rules(t1(doc("Ranges like 9–13 are fine.\n"))))

    def test_p5_you(self):
        self.assertIn("P5", rules(t1(doc("Your queue drains.\n"))))

    def test_p5_we_and_i_limits(self):
        three_we = doc("We add a cache. We add a queue. We add a budget.\n")
        self.assertIn("P5", rules(t1(three_we, "lld")))
        self.assertNotIn("P5", rules(t1(three_we, "decision")))
        self.assertIn("P5", rules(t1(doc("I want agreement on this.\n"), "hld")))
        self.assertNotIn("P5", rules(t1(doc("I want agreement on this.\n"), "decision")))
        self.assertNotIn("P5", rules(t1(doc("Phase I ships first.\n"), "lld")))

    def test_o1_meta_opener(self):
        self.assertIn("O1", rules(t1(doc("This document describes the retry budget.\n"))))
        self.assertIn("O1", rules(t1(doc("The purpose of this design is retries.\n"))))
        self.assertIn("O1", rules(t1("# T\n\n## Purpose\n\nA fact.\n")))

    def test_o1_metadata_skipped(self):
        text = "# T\n\n**Status:** Draft\n\n## Motivation\n\nThe scheduler retries jobs.\n"
        self.assertNotIn("O1", rules(t1(text)))


class SourcingTest(unittest.TestCase):
    OQ_GOOD = (
        "## Open Questions\n\n| Question | Why it matters | What would confirm it | Owner |\n"
        "|---|---|---|---|\n| Is the ratio stable? | Sizes the budget. | Region metrics. | Author |\n"
    )

    def test_e3_good_table(self):
        self.assertEqual(rules(t1(doc("A fact.\n\n" + self.OQ_GOOD))) & {"E3", "P9"}, set())

    def test_e3_wrong_header(self):
        text = doc("A fact.\n\n## Open Questions\n\n| Question | Owner |\n|---|---|\n| Is it stable? | Author |\n")
        self.assertIn("E3", rules(t1(text)))

    def test_e3_no_table_or_rows(self):
        self.assertIn("E3", rules(t1(doc("A fact.\n\n## Open Questions\n\nNothing yet.\n"))))
        text = doc("A fact.\n\n## Open Questions\n\n| Question | Why it matters | What would confirm it | Owner |\n|---|---|---|---|\n")
        self.assertIn("E3", rules(t1(text)))

    def test_e3_tbd_owner(self):
        text = doc(
            "A fact.\n\n## Open Questions\n\n| Question | Why it matters | What would confirm it | Owner |\n"
            "|---|---|---|---|\n| Is it stable? | Sizes it. | Metrics. | TBD |\n"
        )
        self.assertIn("E3", rules(t1(text)))

    def test_e3_placement(self):
        text = doc("A fact.\n\n" + self.OQ_GOOD + "\n## Design\n\nText.\n")
        self.assertIn("E3", rules(t1(text)))
        text = doc("A fact.\n\n" + self.OQ_GOOD + "\n## References\n\n- [Spec](https://example.com)\n")
        self.assertNotIn("E3", rules(t1(text)))

    def test_e2_unlinked_unconfirmed(self):
        text = doc("Whether the ratio holds is unconfirmed.\n\n" + self.OQ_GOOD)
        self.assertIn("E2", rules(t1(text)))

    def test_e2_missing_section(self):
        text = doc("Whether the ratio holds is unconfirmed; see [Open Questions](#open-questions).\n")
        self.assertIn("E2", rules(t1(text)))

    def test_e2_linked_ok(self):
        text = doc("Whether the ratio holds is unconfirmed; see [Open Questions](#open-questions).\n\n" + self.OQ_GOOD)
        self.assertNotIn("E2", rules(t1(text)))

    def test_p6_max_sentence_length(self):
        long = " ".join(["word"] * 45) + "."
        self.assertIn("P6", rules(t1(doc(long + "\n"))))


class Tier2And4Test(unittest.TestCase):
    def test_p6_mean_stats(self):
        para = "\n\n".join("The worker stops." for _ in range(30))
        self.assertIn("P6", rules(lint.lint_text(doc(para + "\n")), "T2"))

    def test_p7_paragraph_cap(self):
        para = " ".join("Sentence number %d is here." % i for i in range(9))
        self.assertIn("P7", rules(lint.lint_text(doc(para + "\n")), "T2"))

    def test_s16_missing_leadin(self):
        text = doc("A fact.\n\n### Bounds\n\nIntro prose.\n\n### Values\n\n| A | B |\n|---|---|\n| x | y |\n\nAfter prose.\n")
        self.assertIn("S16", rules(lint.lint_text(text), "T2"))

    def test_f7_wide_table(self):
        text = doc("The table:\n\n| A | B | C | D | E |\n|---|---|---|---|---|\n| 1 | 2 | 3 | 4 | 5 |\n")
        self.assertIn("F7", rules(lint.lint_text(text), "T2"))

    def test_s4a_order(self):
        text = "# T\n\n## Design\n\nText.\n\n## Motivation\n\nA fact.\n"
        found = lint.lint_text(text, doc_type="lld")
        self.assertIn("S4a", rules(found, "T2"))

    def test_s4c_option_form(self):
        text = "# T\n\n## Background\n\nA fact.\n\n## Option 1: Cache [Preferred]\n\nText.\n\n## Option 2: Queue\n\nText.\n"
        found = lint.lint_text(text, doc_type="decision")
        msgs = [f.message for f in found if f.rule == "S4c"]
        self.assertEqual(len(msgs), 1)
        self.assertIn("References", msgs[0])

    def test_t4_reports(self):
        self.assertIn("P11", rules(lint.lint_text(doc("The worker reads jobs, tasks, events and logs.\n")), "T4"))
        table = doc("The table:\n\n| Item | Note |\n|---|---|\n| Cache | Holds the most recent values. |\n| Queue | Holds all of the pending jobs |\n")
        self.assertIn("F12", rules(lint.lint_text(table), "T4"))
        heads = "# Retry Budget Design\n\n## Background Facts\n\nA fact.\n\n## Retry budget details\n\nMore.\n\n## Queue Drain Order\n\nMore.\n"
        self.assertIn("S15", rules(lint.lint_text(heads), "T4"))
        self.assertIn("S19", rules(lint.lint_text(doc("The “budget” is fixed.\n")), "T4"))

    def test_fix_curly_quotes_and_double_spaces(self):
        text = doc("The “budget”  is fixed.\n\nThe `a  b` literal stays.\n\n```text\nkeep  this\n```\n")
        fixed, n = lint.fix_text(text)
        self.assertEqual(n, 1)
        self.assertIn('The "budget" is fixed.', fixed)
        self.assertIn("`a  b`", fixed)
        self.assertIn("keep  this", fixed)
        self.assertEqual(rules(lint.lint_text(fixed)) & {"S19"}, set())

    def test_fix_leaves_indented_code_alone(self):
        code = '    assert "a  b" != "a b"\n\n\tx  = “y”\n'
        text = doc("Example:\n\n%s\nThe  end.\n\n- item\n    - nested  item\n" % code)
        fixed, n = lint.fix_text(text)
        self.assertIn(code, fixed)
        self.assertIn("The end.", fixed)
        self.assertIn("- nested item", fixed)
        self.assertEqual(n, 2)
        self.assertEqual(rules(lint.lint_text(fixed)) & {"S19"}, set())


class CliTest(unittest.TestCase):
    def _run(self, text, *args):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "doc.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            proc = subprocess.run([sys.executable, LINT_PY, path, *args], capture_output=True, text=True)
            with open(path, encoding="utf-8") as fh:
                after = fh.read()
            return proc, after, path

    def test_clean_exit_zero(self):
        proc, _, _ = self._run(CLEAN_LLD, "--type", "lld")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(proc.stdout.strip(), "")

    def test_t1_exit_one_and_text_format(self):
        proc, _, path = self._run(doc("The worker MUST stop.\n"))
        self.assertEqual(proc.returncode, 1)
        self.assertRegex(proc.stdout, r"^%s:\d+: \[T1 P1\] .+ \| .+" % re.escape(path))

    def test_json_output(self):
        proc, _, _ = self._run(doc("The worker probably stops.\n"), "--json")
        data = json.loads(proc.stdout)
        self.assertTrue(any(d["rule"] == "P3" and d["tier"] == "T1" for d in data))
        self.assertEqual(set(data[0]), {"line", "tier", "rule", "message", "excerpt"})

    def test_fix_in_place(self):
        proc, after, _ = self._run(doc("The budget  is “fixed”.\n"), "--fix")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn('The budget is "fixed".', after)


if __name__ == "__main__":
    unittest.main()
