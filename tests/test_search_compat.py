import importlib.util
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from mkdocs.exceptions import PluginError

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("search_compat", ROOT / "hooks/search_compat.py")
compat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compat)


class SearchCompatibilityTests(unittest.TestCase):
    def segment(self, query, words, body):
        source = "function segment" + body + "; console.log(JSON.stringify([...segment("
        source += json.dumps(query) + "," + json.dumps(dict.fromkeys(words, True)) + ")]));"
        result = subprocess.run(["node", "-e", source], check=True, capture_output=True, encoding="utf-8")
        return json.loads(result.stdout)

    def test_whole_word_includes_last_character(self):
        for query, words in [("校园网", ["校园", "校园网"]), ("奖学金", ["奖", "奖学金"])]:
            with self.subTest(query=query):
                self.assertNotEqual(self.segment(query, words, compat.ORIGINAL), [query])
                self.assertEqual(self.segment(query, words, compat.FIXED), [query])

    def test_single_character_tail_is_retained(self):
        self.assertEqual(self.segment("校园跑", ["校园", "跑"], compat.FIXED), ["校园", "跑"])

    def test_single_and_unknown_words(self):
        self.assertEqual(self.segment("网", ["网"], compat.FIXED), ["网"])
        self.assertEqual(self.segment("未知词", [], compat.FIXED), ["未知词"])

    def test_unknown_or_duplicate_worker_fails(self):
        for source in ["unknown worker", compat.ORIGINAL * 2]:
            with self.assertRaises(PluginError):
                compat.patch_worker(source)

    def test_nested_pages_and_repeated_build(self):
        with TemporaryDirectory() as directory:
            site = Path(directory)
            worker = site / "assets/javascripts/workers/search.old.min.js"
            worker.parent.mkdir(parents=True)
            worker.write_text("function segment" + compat.ORIGINAL + "\n//# sourceMappingURL=old.map", encoding="utf-8")
            page = site / "nested/index.html"
            page.parent.mkdir()
            page.write_text('worker: "../assets/javascripts/workers/search.old.min.js"', encoding="utf-8")
            config = SimpleNamespace(site_dir=directory)
            compat.on_post_build(config)
            first = page.read_text(encoding="utf-8")
            self.assertIn("search.fjnu-", first)
            patched = list(worker.parent.glob("search.fjnu-*.min.js"))
            self.assertEqual(len(patched), 1)
            self.assertNotIn("sourceMappingURL", patched[0].read_text(encoding="utf-8"))
            compat.on_post_build(config)
            self.assertEqual(page.read_text(encoding="utf-8"), first)


if __name__ == "__main__":
    unittest.main()
