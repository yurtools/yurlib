"""Small routing/command fixtures; no application builds or external services."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("verification", Path(__file__).with_name("verification.py"))
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


class Verification(unittest.TestCase):
    def test_documentation_never_rebuilds_even_when_broader_level_chosen(self):
        for level in ["targeted", "full-unit", "extended"]:
            result = verify.plan(Path.cwd(), ["docs/architecture.md", "services/yurlib-server/AGENTS.md"], level)
            self.assertFalse(any(result[k] for k in ["backend", "frontend", "compose"]))

    def test_selected_backend_compiles_prerequisites_without_their_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            test = root / "services/yurlib-server/src/test/java/FooTest.java"
            test.parent.mkdir(parents=True)
            test.write_text("package demo; class FooTest { Foo foo; }")
            result = verify.plan(root, ["services/yurlib-server/src/main/java/Foo.java"], "targeted")
            self.assertEqual(result["modules"], ["services/yurlib-server"])
            commands = verify.commands(result, "backend")
            self.assertIn("-DskipTests", commands[0])
            self.assertIn("-am", commands[0])
            self.assertIn("-Dtest=demo.FooTest", commands[1])
            self.assertNotIn("-am", commands[1])
            self.assertFalse(result["frontend"])
            self.assertFalse(result["compose"])

    def test_no_test_association_does_not_infer_all_tests(self):
        result = verify.plan(Path.cwd(), ["services/yurlib-server/src/main/resources/application.yaml"], "targeted")
        commands = verify.commands(result, "backend")
        self.assertEqual(len(commands), 1)
        self.assertIn("-DskipTests", commands[0])

    def test_frontend_includes_are_relative_to_angular_source_root(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            test = root / "web/yurlib-web/src/app/foo.spec.ts"
            test.parent.mkdir(parents=True)
            test.write_text("fixture")
            result = verify.plan(root, ["web/yurlib-web/src/app/foo.html"], "targeted")
            commands = verify.commands(result, "frontend")
            self.assertIn("--include=app/foo.spec.ts", commands[1])
            self.assertFalse(result["backend"])
            self.assertFalse(result["compose"])

    def test_full_unit_omits_extended_maven_gates(self):
        result = verify.plan(Path.cwd(), ["pom.xml"], "full-unit")
        self.assertEqual(verify.commands(result, "backend"), [["./mvnw", "-B", "package"]])
        result = verify.plan(Path.cwd(), ["pom.xml"], "extended")
        self.assertEqual(verify.commands(result, "backend"), [["./mvnw", "-B", "verify"]])

    def test_runtime_markdown_and_renamed_code_are_not_docs_only(self):
        result = verify.plan(Path.cwd(), ["services/yurlib-server/src/main/resources/file.md", "docs/file.md"], "targeted")
        self.assertTrue(result["backend"])

    def test_ops_and_dependencies_select_only_needed_jobs(self):
        result = verify.plan(Path.cwd(), ["ops/recovery.py"], "targeted")
        self.assertTrue(result["compose"])
        self.assertFalse(result["backend"])
        result = verify.plan(Path.cwd(), ["web/yurlib-web/package-lock.json"], "targeted")
        self.assertTrue(result["dependencies"])
        self.assertTrue(result["frontend"])
        self.assertFalse(result["backend"])
