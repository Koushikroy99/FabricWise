"""Direct affinity tests with the production evidence resolver, independent of graph engine."""
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import yaml

from fabricwise.checks import affinity, evidence
from fabricwise.evidence import ClaimRequest, resolve_evidence
from fabricwise.models.evidence import Evidence
from fabricwise.models.snapshot import InfrastructureSnapshot
from fabricwise.models.workload import WorkloadPolicy


class AffinityTests(unittest.TestCase):
    def setUp(self):
        self.raw = yaml.safe_load(Path("examples/assessments/numa_affinity_local.yaml").read_text())
        self.stamp = datetime(2026, 12, 31, tzinfo=UTC)

    def ctx(self):
        snapshot = InfrastructureSnapshot.model_validate(self.raw["snapshot"])
        policy = WorkloadPolicy.model_validate(self.raw["policy"])
        selected = {"gpus": tuple(g.id for g in snapshot.gpus),
                    "network_adapters": tuple(n.id for n in snapshot.network_adapters)}
        reqs = affinity.evidence_requirements(policy.workload.network)
        requests = [ClaimRequest(resource_id=r, attribute=a, requirement=req)
                    for a, req in reqs.items() for group in selected.values() for r in group]
        report = resolve_evidence(snapshot, [Evidence.model_validate(r) for r in self.raw["evidence"]],
                                  requests, as_of=self.stamp)
        values = {p.original.id: p.normalized_value for p in report.provenance}
        rows = {(r.resource_id, r.attribute): r for r in report.results}
        def value(r, a, observed=False):
            claim = rows.get((r, a))
            return (values[claim.applicable_evidence_ids[0]] if claim and
                    claim.status.value == "CONSISTENT" and claim.applicable_evidence_ids else None)
        def ids(resources, a):
            return sorted({i for r in resources if (r, a) in rows
                           for i in rows[r, a].applicable_evidence_ids + rows[r, a].excluded_evidence_ids})
        return SimpleNamespace(snapshot=snapshot, policy=policy, selected=selected,
                               invalid={k: () for k in selected}, evaluated_at=self.stamp,
                               value=value, evidence_ids=ids, requirements=reqs, evidence_report=report)

    def record(self):
        return next(r for r in self.raw["evidence"] if r["id"]=="synthetic-numa-nic-0-0")

    def status(self):
        return affinity.evaluate(self.ctx())[0].status.value

    def test_local(self):
        self.assertEqual(self.status(), "PASS")

    def test_cross(self):
        self.record()["value"] = 1
        self.assertEqual(self.status(), "FAIL")

    def test_advisory(self):
        self.record()["value"] = 1
        self.raw["policy"]["workload"]["classifications"]["network.affinity.same_numa"] = "ADVISORY"
        self.assertEqual(self.status(), "WARNING")

    def test_missing(self):
        self.raw["evidence"].remove(self.record())
        self.assertEqual(self.status(), "UNKNOWN")
        self.assertEqual(evidence.freshness(self.ctx()), [])

    def test_stale(self):
        self.record()["observed_at"] = self.stamp - timedelta(hours=1)
        self.assertEqual(self.status(), "UNKNOWN")

    def test_negative(self):
        self.record()["value"] = -1
        self.assertEqual(self.status(), "UNKNOWN")

    def test_fraction(self):
        self.record()["value"] = .5
        self.assertEqual(self.status(), "UNKNOWN")

    def test_declared_not_observed(self):
        self.record()["evidence_type"] = "declared"
        self.assertEqual(self.status(), "UNKNOWN")

    def test_conflict(self):
        self.raw["evidence"].append({**self.record(), "id": "conflicting-numa", "value": 1})
        self.assertEqual(self.status(), "UNKNOWN")

    def test_wrong_scope(self):
        self.record()["measurement_scope"] = "other"
        self.assertEqual(self.status(), "UNKNOWN")

    def test_unpaired(self):
        self.raw["snapshot"]["topology_connections"] = [
            e for e in self.raw["snapshot"]["topology_connections"] if e["id"] != "pcie-0-0"]
        self.assertEqual(self.status(), "UNKNOWN")

    def test_inactive(self):
        del self.raw["policy"]["workload"]["network"]["affinity"]
        self.assertEqual(affinity.evaluate(self.ctx()), [])

    def test_invalid_cross_host(self):
        for edge in self.raw["snapshot"]["topology_connections"]:
            if edge["id"] == "pcie-0-0":
                edge["target_id"] = "nic-1-0"
        with self.assertRaises(ValueError):
            self.ctx()

    def test_declared_conflict(self):
        self.raw["snapshot"]["cpus"].append({"id":"cpu-test","node_id":"node-0","numa_node":1})
        self.raw["snapshot"]["topology_connections"].append({
            "id":"numa-cpu-nic", "source_id":"nic-0-0","target_id":"cpu-test","connection_type":"numa_affinity"})
        self.assertEqual(self.status(), "UNKNOWN")
