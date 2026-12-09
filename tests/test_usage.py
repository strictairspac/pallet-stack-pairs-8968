from app import usage
from app.domain.contracts import BASE_QUERY
from tests.support import CatalogCase, VIEWER


class UsageLedgerTests(CatalogCase):
    def plan(self):
        return [item["id"] for item in self.catalog.search(VIEWER, BASE_QUERY)["items"]]

    def dispatch(self, ticket="CAR-90", key="dispatch-90"):
        body = {"command": "dispatch_pairs",
                "payload": {"dispatch": ticket, "sheet": f"OUT-{ticket}", "manifest": BASE_QUERY,
                            "selected_pairs": self.plan()},
                "expected_generation": self.catalog.status()["generation"]}
        return self.edit("operate", body, key)

    def ledger(self):
        with self.catalog.store.transaction() as db:
            return usage.counts(db)

    def test_dispatch_records_usage_and_retry_does_not_recount(self):
        self.seed()
        pairs = self.plan()
        body = {"command": "dispatch_pairs",
                "payload": {"dispatch": "CAR-90", "sheet": "OUT-CAR-90", "manifest": BASE_QUERY,
                            "selected_pairs": pairs},
                "expected_generation": self.catalog.status()["generation"]}
        result = self.edit("operate", body, "dispatch-90")
        self.assertEqual(self.ledger(), {"TALL-T9": 2})
        self.assertEqual(result["usage"], [{"saddle": "TALL-T9", "quantity": 2, "dispatch": "CAR-90"}])
        replay = self.edit("operate", body, "dispatch-90")
        self.assertEqual(replay, result)
        self.assertEqual(self.ledger(), {"TALL-T9": 2})

    def test_usage_ledger_survives_rollback(self):
        generation = self.seed()
        self.dispatch()
        marked = self.ledger()
        self.edit("stage", {"policy": {"turning_gap": 15, "max_group": 8, "max_saddle_models": 5,
                                       "max_tier": 2, "marker": 7}}, "stage-one")
        staged = self.edit("stage", {"policy": {"turning_gap": 15, "max_group": 8, "max_saddle_models": 5,
                                                "max_tier": 2, "marker": 8}}, "stage-two")["revision"]
        newer = self.edit("publish", {"revision": staged,
                                      "expected_generation": self.catalog.status()["generation"]}, "newer")["generation"]
        rolled = self.edit("rollback", {"expected_generation": newer, "target_generation": generation}, "rollback")
        self.assertEqual(self.ledger(), marked)
        self.assertEqual(rolled["generation"] > newer, True)

    def test_usage_counts_one_unit_per_position(self):
        self.seed()
        self.edit("operate", {"command": "dispatch_pairs", "expected_generation": 1,
                              "payload": {"dispatch": "CAR-91", "sheet": "OUT-CAR-91",
                                          "manifest": dict(BASE_QUERY, bottoms=["BASE-01"], tops=["TOP-01"]),
                                          "selected_pairs": ["BASE-01:TOP-01:TALL-T9"]}}, "one")
        self.assertEqual(self.ledger(), {"TALL-T9": 1})
