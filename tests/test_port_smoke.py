import ast
import pathlib
import unittest
from jinja2 import Environment, FileSystemLoader

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"

class EvaPortSmokeTests(unittest.TestCase):
    def test_python_files_parse(self):
        files = list((ROOT / "app").glob("*.py"))
        self.assertGreaterEqual(len(files), 4)
        for path in files:
            with self.subTest(path=str(path)):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_all_templates_compile(self):
        env = Environment(loader=FileSystemLoader(str(TEMPLATES)))
        for path in sorted(TEMPLATES.glob("*.html")):
            with self.subTest(template=path.name):
                env.get_template(path.name)

    def test_expected_workspace_templates_exist(self):
        expected = ["landing.html", "auth.html", "dashboard.html", "chat.html",
                    "vision.html", "hearing.html", "files.html", "tts.html",
                    "settings.html", "profile.html"]
        for name in expected:
            with self.subTest(template=name):
                self.assertTrue((TEMPLATES / name).is_file())

    def test_python_routes_and_helpers_are_wired(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        ai = (ROOT / "app" / "ai.py").read_text(encoding="utf-8")
        for route in ['"/health"', '"/auth/google"', '"/dashboard"', '"/vision"',
                      '"/hearing"', '"/files"', '"/tts"', '"/settings"', '"/profile"', '"/speak"']:
            with self.subTest(route=route):
                self.assertIn(route, main)
        for helper in ["transcribe_audio", "analyze_document", "def speech("]:
            with self.subTest(helper=helper):
                self.assertIn(helper, ai)

    def test_no_script_tags_in_ported_templates(self):
        names = ["landing.html", "auth.html", "dashboard.html",
                 "hearing.html", "files.html", "tts.html"]
        for name in names:
            content = (TEMPLATES / name).read_text(encoding="utf-8").lower()
            with self.subTest(template=name):
                self.assertNotIn("<script", content)

if __name__ == "__main__":
    unittest.main()
