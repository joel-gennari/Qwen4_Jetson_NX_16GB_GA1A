"""Synthetic JSON files, local queue and scripted responses only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ga1a_worker import contracts, engine, jobs, recovery
from ga1a_worker.test_engine import Model, PowerLoss


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.fare = dict(type="object", properties={"cents": dict(type="integer", minimum=0)},
                         required=["cents"], additionalProperties=False)
        self.rule = dict(id="price_contract", path="fare.json", schema_id="fare")
        self.step = dict(id="edit", work="Increase the price.", target="fare.json", needs=[],
                         reads=[], checks=[self.rule])
        self.plan = dict(goal="Update fare.", rules=[], schemas=dict(fare=self.fare),
                         steps=[self.step], integration=[self.rule], baseline=[self.rule])

    def review(self, text, schema):
        contracts.validate(schema)
        return contracts.review(text, self.rule, {"fare": schema}, recovery._unique)

    def test_reject_unsupported_and_unbounded_plan(self):
        nested = dict(type="null")
        for _ in range(12):
            nested = dict(type="array", items=nested)
        for spec in ({}, True, nested, {"type": "string", "pattern": "abc"},
                     {"type": "array", "items": {"$ref": "https://example.org"}},
                     {"type": "object", "additionalProperties": 1},
                     dict(type="object", required=["unknown"]), dict(type=["number"]),
                     dict(type="number", minimum=False), dict(type="integer", enum=[True]),
                     dict(type="number", enum=[1, 1.0]), dict(type="number", minimum=3, maximum=2),
                     dict(type="array", minItems=-1), dict(type="array", maxItems=1.5),
                     dict(type="string", enum=["x" * 65536])):
            with self.subTest(kind=type(spec)), self.assertRaises(ValueError):
                jobs.validate(dict(self.plan, schemas=dict(fare=spec)))
        for schemas in (None, {}, {"other": self.fare}, {"../../bad": self.fare}):
            with self.assertRaises(ValueError):
                jobs.validate(dict(self.plan, schemas=schemas))
        for raw in (b'{"schemas":{"x":1,"x":2}}', b'{"schemas":{"x":1e99999999999999999999999}}',
                     b'{"schemas":{"x":{"maximum":0.10000000000000001}}}'):
            with self.assertRaises(ValueError):
                jobs.parse(raw)

    def test_values_and_number_precision(self):
        for text in ("1", "1.0", "1e2", "0"):
            self.assertFalse(self.review(text, dict(type="integer", minimum=0)))
        for text in ("true", "1.01", "1.000000000000000000001", '"1"', "-0.1"):
            self.assertTrue(self.review(text, dict(type="integer", minimum=0)))
        spec = dict(type="number", maximum=0.1)
        self.assertFalse(self.review("0.1", spec))
        self.assertTrue(self.review("0.100000000000000000001", spec))
        for text in ("NaN", "Infinity", "-Infinity", "1e309", "1e-500", "1" * 129,
                     '{"x":1,"x":2}', '"\\ud800"', "["*32 + "0" + "]"*32, "{"):
            self.assertEqual(self.review(text, dict(type="object"))[0]["keyword"], "json")

    def test_nested_arrays_enums_and_private_paths(self):
        spec = dict(type="array", minItems=1, maxItems=3, items=dict(type="object",
                    properties={"a/b~": dict(type="string", enum=["a", "bc"], minLength=1, maxLength=2)},
                    required=["a/b~"], additionalProperties=False))
        self.assertFalse(self.review('[{"a/b~":"bc"}]', spec))
        self.assertEqual(self.review("[]", spec)[0]["keyword"], "minItems")
        details = self.review('[{"a/b~":"xyz"},{"untrusted":true},{}]', spec)
        self.assertEqual(len(details), 3)
        self.assertEqual(details[0]["path"], "/0/a~1b~0")
        self.assertEqual([x["keyword"] for x in details], ["enum", "maxLength", "additionalProperties"])
        self.assertNotIn("untrusted", json.dumps(details))
        self.assertNotIn("xyz", json.dumps(details))
        self.assertEqual(self.review("[{}]", spec)[0]["keyword"], "required")

    def submit(self, automatic=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        project = base / "work"
        project.mkdir()
        self.path = project / "fare.json"
        self.path.write_text('{"cents":1}\n')
        self.queue = jobs.Queue(base / "state")
        self.key = self.queue.submit(project, self.plan, allow_read=True, allow_edits=automatic)["id"]

    def run_once(self, model):
        engine.serve(self.queue, model, once=True)
        return engine.control(self.queue, self.key, "status")

    def test_preflight_retry_approval_restart_and_independent_checks(self):
        self.submit()
        model = Model('{"cents":-1}', '{"cents":2}')
        with patch.object(recovery.Workspace, "propose", side_effect=AssertionError):
            failure = self.run_once(model)
        details = [dict(rule="price_contract", path="/cents", keyword="minimum")]
        self.assertEqual(failure["diagnostics"]["edit"], details)
        self.assertEqual(failure["failed"], {"edit": ["price_contract"]})
        status = self.run_once(model)
        self.assertEqual(status["status"], "waiting_approval")
        self.assertEqual(model.sent[1]["previous_candidate_diagnostics"], details)
        self.assertNotIn("schemas", model.sent[1])
        self.assertEqual(self.path.read_text(), '{"cents":1}\n')
        with self.queue.locked() as fd:
            changed = self.queue.load(fd, self.key)
            changed["plan"]["schemas"]["fare"]["properties"]["cents"]["minimum"] = 100
            with self.assertRaises(ValueError):
                self.queue.workspace(changed)
        engine.control(self.queue, self.key, "approve", status["digest"])
        with patch.object(recovery.Workspace, "verify", side_effect=PowerLoss), self.assertRaises(PowerLoss):
            self.run_once(model)
        self.queue = jobs.Queue(self.queue.root)
        with patch.object(contracts, "review", wraps=contracts.review) as review:
            status = self.run_once(model)
        self.assertEqual(review.call_count, 3)  # Applied, final step, integration.
        self.assertEqual(status["status"], "complete")
        self.assertNotIn("diagnostics", status)
        self.assertEqual(status["attempts"], 2)
        self.assertFalse(status["satisfied"])
        self.assertEqual(self.path.read_text(), '{"cents":2}\n')

    def test_rollback_on_wrong_value_and_final_block(self):
        self.step["checks"].append(dict(id="exact_price", path="fare.json", json={"cents": 3}))
        self.plan["schemas"]["limit"] = dict(type="object", properties={"cents": dict(type="integer", maximum=2)})
        self.plan["integration"] = [dict(self.rule, schema_id="limit")]
        self.submit(True)
        model = Model('{"cents":2}', '{"cents":3}')
        self.assertEqual(self.run_once(model)["failed"], {"edit": ["exact_price"]})
        self.assertEqual(self.path.read_text(), '{"cents":1}\n')
        status = self.run_once(model)
        self.assertEqual(status["reason"], "final_checks")
        self.assertEqual(status["failed"], {"@integration": ["price_contract"]})

    def test_baseline_refuses_wrong_type(self):
        self.plan["schemas"]["other"] = dict(type="boolean")
        self.plan["baseline"] = [dict(self.rule, schema_id="other")]
        with self.assertRaisesRegex(ValueError, "Baseline"):
            self.submit()
