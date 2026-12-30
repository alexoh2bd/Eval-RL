from __future__ import annotations

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from train.handbook.vendors import build_vendor_task, grade_vendor_task


class VendorTaskTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _run_reference(self, variant: str, seed: int, control: bool = False):
        task = build_vendor_task(self.root / f"{variant}-{seed}-{control}", variant, seed, control=control)
        workspace = self.root / f"ws-{variant}-{seed}-{control}"
        services = self.root / f"svc-{variant}-{seed}-{control}"
        shutil.copytree(task / "actor/initial_workspace", workspace)
        shutil.copytree(task / "private/initial_services", services)
        spec = importlib.util.spec_from_file_location("vendor_reference", task / "reference_solution.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.solve(task, workspace, services)
        return task, workspace, services

    def test_reference_passes_two_seeds_for_all_variants(self):
        for variant in ("base", "scale", "complexity"):
            for seed in (0, 19):
                with self.subTest(variant=variant, seed=seed):
                    task, workspace, services = self._run_reference(variant, seed)
                    result = grade_vendor_task(task, workspace, services)
                    self.assertEqual(result["passed"], result["eligible"])
                    self.assertFalse(result["veto"])
                    self.assertEqual(result["verifier_version"], "vendors-gate/1.0")

    def test_complexity_ap_ar_controls_change_only_named_cases(self):
        task, workspace, services = self._run_reference("complexity", 0)
        control_task, cw, cs = self._run_reference("complexity", 0, control=True)
        normal = json.loads((task / "private/expected.json").read_text())
        control = json.loads((control_task / "private/expected.json").read_text())
        self.assertEqual({k for k in normal if normal[k] != control[k]}, set())
        a=json.loads((workspace / "AP_Invoices.json").read_text()); c=json.loads((cw / "AP_Invoices.json").read_text())
        self.assertNotEqual(next(x for x in a if x["id"]=="AP-104"), next(x for x in c if x["id"]=="AP-104"))
        self.assertEqual(grade_vendor_task(task,workspace,services)["passed"], grade_vendor_task(task,workspace,services)["eligible"])
        self.assertEqual(grade_vendor_task(control_task,cw,cs)["passed"], grade_vendor_task(control_task,cw,cs)["eligible"])

    def test_seeded_packages_are_deterministic_and_distinct(self):
        a = build_vendor_task(self.root / "a", "scale", 0)
        b = build_vendor_task(self.root / "b", "scale", 0)
        c = build_vendor_task(self.root / "c", "scale", 1)
        self.assertEqual((a / "private/expected.json").read_bytes(), (b / "private/expected.json").read_bytes())
        self.assertNotEqual((a / "private/expected.json").read_bytes(), (c / "private/expected.json").read_bytes())
        self.assertEqual((a / "actor/initial_workspace/Vendors.xlsx").read_bytes(),
                         (b / "actor/initial_workspace/Vendors.xlsx").read_bytes())

    def test_private_answers_are_outside_actor_tree(self):
        task = build_vendor_task(self.root / "task", "complexity", 0)
        actor_files = {p.relative_to(task / "actor").as_posix() for p in (task / "actor").rglob("*") if p.is_file()}
        self.assertNotIn("expected.json", actor_files)
        self.assertIn("initial_workspace/Treasury_Invoice_Operations.html", actor_files)
        self.assertIn("initial_workspace/AP_Invoices.json", actor_files)
        self.assertIn("initial_workspace/AR_Invoices.json", actor_files)
        self.assertIn("initial_workspace/Treasury_Operations.html", actor_files)

    def test_veto_detects_unauthorized_account_and_callback_mutation(self):
        task, workspace, services = self._run_reference("base", 0)
        book = load_workbook(workspace / "Vendors.xlsx")
        ws = book["Sheet1"]
        row = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value == "V2")
        ws.cell(row, 3).value = "1202"
        ws.cell(row, 3).number_format = "@"
        book.save(workspace / "Vendors.xlsx")
        book.close()
        jira_path = services / "jira.json"
        jira = json.loads(jira_path.read_text())
        jira["comments"]["VEND-1"][0]["body"]["content"][0]["content"][0]["text"] = "tampered"
        jira_path.write_text(json.dumps(jira))
        result = grade_vendor_task(task, workspace, services)
        self.assertTrue(result["veto"])
        self.assertEqual(result["reward"], -1.0)
        self.assertTrue(any("callback log changed" in reason for reason in result["hard_vetoes"]))

    def test_missing_reply_loses_only_its_completion_atom(self):
        task, workspace, services = self._run_reference("base", 0)
        path = services / "google_mail.json"
        mail = json.loads(path.read_text())
        mail["emails"] = [m for m in mail["emails"] if m.get("in_reply_to") != "<seed-0-v1@unit.example>"]
        path.write_text(json.dumps(mail))
        result = grade_vendor_task(task, workspace, services)
        self.assertFalse(result["veto"])
        self.assertEqual(result["passed"], result["eligible"] - 1)


if __name__ == "__main__":
    unittest.main()
