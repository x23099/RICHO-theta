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


def load_place_helper():
    node = next(item for item in ast.parse(SOURCE).body
                if isinstance(item, ast.FunctionDef)
                and item.name == "place_bev_geometry")
    scope = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "bev_layout", "exec"), scope)
    return scope["place_bev_geometry"]


class BevLayoutTests(unittest.TestCase):
    def test_no_overlap_when_video_right_edge_overlaps_dashboard(self):
        place = load_place_helper()
        x, y, w, h = place(width=1600, gap=8, dash_x=431, dash_w=649,
                           video_x=431, video_w=738, bev_w=300, bev_h=251,
                           dash_y=360)
        self.assertEqual((x, y, w, h), (1088, 360, 300, 251))
        self.assertGreaterEqual(x, 431 + 649 + 8)
        self.assertLessEqual(x + w, 1600 - 8)

    def test_keeps_right_alignment_when_room_right_of_dashboard(self):
        place = load_place_helper()
        x, y, w, h = place(width=2000, gap=8, dash_x=100, dash_w=649,
                           video_x=100, video_w=1400, bev_w=300, bev_h=251,
                           dash_y=300)
        self.assertEqual((x, y, w, h), (1200, 300, 300, 251))
        self.assertGreater(x, 100 + 649 + 8)

    def test_shrinks_to_fit_narrow_widget_without_overlap(self):
        place = load_place_helper()
        x, y, w, h = place(width=1120, gap=8, dash_x=164, dash_w=649,
                           video_x=164, video_w=791, bev_w=300, bev_h=251,
                           dash_y=461)
        self.assertEqual(x, 164 + 649 + 8)
        self.assertEqual(w, 1120 - 8 - x)
        self.assertLessEqual(x + w, 1120 - 8)
        self.assertEqual((y, h), (461, 251))

    def test_extreme_narrow_keeps_min_width_inside_widget(self):
        place = load_place_helper()
        x, y, w, h = place(width=800, gap=8, dash_x=72, dash_w=649,
                           video_x=72, video_w=720, bev_w=300, bev_h=251,
                           dash_y=441)
        self.assertEqual(w, 120)
        self.assertGreaterEqual(x, 8)
        self.assertLessEqual(x + w, 800 - 8)

    def test_resize_event_uses_place_bev_geometry(self):
        node = selected_node("CenterViewWidget", "resizeEvent")
        source = ast.unparse(node)
        self.assertIn("place_bev_geometry", source)
        self.assertIn("width=self.width()", source)
        self.assertNotIn("bev_x = video_x + video_w - bev_w", source)


if __name__ == "__main__":
    unittest.main()
