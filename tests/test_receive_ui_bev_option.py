"""Source-level checks for the receiver UI --show-bev option (no ROS/Qt start)."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
UI_PATH = ROOT / "src/webrtc_receive_ui.py"
SOURCE = UI_PATH.read_text()


def selected_node(*names):
    node = ast.parse(SOURCE)
    for name in names:
        node = next(item for item in node.body
                    if getattr(item, "name", None) == name)
    return node


def call_name(call):
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


class ShowBevOptionTests(unittest.TestCase):
    def test_parser_has_show_bev_flag_default_false(self):
        node = selected_node("main")
        found = []
        for item in ast.walk(node):
            if not isinstance(item, ast.Call):
                continue
            if call_name(item) != "add_argument" or not item.args:
                continue
            if not (isinstance(item.args[0], ast.Constant)
                    and item.args[0].value == "--show-bev"):
                continue
            found.append(item)
        self.assertEqual(len(found), 1)
        call = found[0]
        keywords = {kw.arg: kw.value for kw in call.keywords}
        self.assertIsInstance(keywords.get("action"), ast.Constant)
        self.assertEqual(keywords["action"].value, "store_true")
        # Default must stay hidden: either no default or default False.
        if "default" in keywords:
            self.assertIsInstance(keywords["default"], ast.Constant)
            self.assertIs(keywords["default"].value, False)
        self.assertIn("bird's-eye view", ast.unparse(keywords["help"]).lower())

    def test_init_ui_passes_show_bev_to_center_widget(self):
        node = selected_node("ThetaDriverUI", "init_ui")
        calls = [item for item in ast.walk(node)
                 if isinstance(item, ast.Call) and call_name(item) == "CenterViewWidget"]
        self.assertEqual(len(calls), 1)
        keywords = {kw.arg: ast.unparse(kw.value) for kw in calls[0].keywords}
        self.assertEqual(keywords.get("show_bev"), "self.args.show_bev")

    def test_center_widget_defaults_to_hidden_and_hides_only_when_not_shown(self):
        node = selected_node("CenterViewWidget", "__init__")
        args = node.args.args
        defaults = node.args.defaults
        default_map = {a.arg: d for a, d in zip(args[len(args) - len(defaults):], defaults)}
        self.assertIn("show_bev", default_map)
        self.assertIsInstance(default_map["show_bev"], ast.Constant)
        self.assertIs(default_map["show_bev"].value, False)

        # Find the direct statement containing self.bev_label.hide().
        parent = {}
        for item in ast.walk(node):
            for child in ast.iter_child_nodes(item):
                parent[child] = item

        def is_bev_hide(item):
            return (isinstance(item, ast.Call)
                    and isinstance(item.func, ast.Attribute)
                    and item.func.attr == "hide"
                    and isinstance(item.func.value, ast.Attribute)
                    and item.func.value.attr == "bev_label")

        hides = [item for item in ast.walk(node) if is_bev_hide(item)]
        self.assertEqual(len(hides), 1)
        guard = parent[parent[hides[0]]]  # hide() <- Expr <- If
        self.assertIsInstance(guard, ast.If)
        self.assertEqual(ast.unparse(guard.test), "not show_bev")

        # The rear label remains hidden unconditionally.
        rear_hides = [
            item for item in node.body
            if isinstance(item, ast.Expr) and isinstance(item.value, ast.Call)
            and isinstance(item.value.func, ast.Attribute)
            and item.value.func.attr == "hide"
            and isinstance(item.value.func.value, ast.Attribute)
            and item.value.func.value.attr == "rear_label"]
        self.assertEqual(len(rear_hides), 1)

    def test_bev_is_still_fed_every_frame(self):
        source = SOURCE
        self.assertIn("self.center_widget.set_bev_image(bev_view)", source)
        self.assertIn("self.bev_map = make_theta_bev_map(", source)


if __name__ == "__main__":
    unittest.main()
