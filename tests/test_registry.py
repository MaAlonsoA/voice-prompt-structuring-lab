from copy import deepcopy
import unittest

from scripts.check_registry import TABLES, validate


class RegistryTests(unittest.TestCase):
    def test_traceability(self):
        sha, page = "d"*40, "docs/test.md"
        tables = {name:[{key:"one"}] for name,key in TABLES.items()}
        tables["experiments_log"][0].update(exp_id="EXP-1",git_commit=sha,
                                            n_items="5",hypothesis_ids="one")
        tables["failures_and_findings"][0].update(phase_or_exp="EXP-1",doc_reference=page)
        tables["research_leads"][0].update(reference=page,linked_hypothesis="one")
        self.assertEqual(validate(tables,{sha},{page})["experiments_log"],1)
        for table, field, value in [
                ("experiments_log","git_commit","0"*40), ("experiments_log","n_items","-1"),
                ("failures_and_findings","phase_or_exp","EXP-1;EXP-2"),
                ("failures_and_findings","doc_reference","missing.md"),
                ("research_leads","linked_hypothesis","one;two")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = deepcopy(tables)
                bad[table][0][field] = value
                validate(bad,{sha},{page})
        tables["models_candidates"] *= 2
        with self.assertRaises(ValueError):
            validate(tables,{sha},{page})
