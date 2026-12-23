"""Tests for the receiver UI --show-bev option and floor-projection BEV helpers."""
import ast
import json
import math
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import theta_floor_bev as fb  # noqa: E402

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


def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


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
        if "default" in keywords:
            self.assertIsInstance(keywords["default"], ast.Constant)
            self.assertIs(keywords["default"].value, False)
        help_text = ast.unparse(keywords["help"]).lower()
        self.assertIn("floor-projection", help_text)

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
        guard = parent[parent[hides[0]]]
        self.assertIsInstance(guard, ast.If)
        self.assertEqual(ast.unparse(guard.test), "not show_bev")

        rear_hides = [
            item for item in node.body
            if isinstance(item, ast.Expr) and isinstance(item.value, ast.Call)
            and isinstance(item.value.func, ast.Attribute)
            and item.value.func.attr == "hide"
            and isinstance(item.value.func.value, ast.Attribute)
            and item.value.func.value.attr == "rear_label"]
        self.assertEqual(len(rear_hides), 1)

    def test_resize_event_and_update_frame_use_floor_bev(self):
        resize_src = ast.unparse(selected_node("CenterViewWidget", "resizeEvent"))
        self.assertIn("self.show_bev", resize_src)
        self.assertIn("_resize_with_bev", resize_src)
        self.assertIn("_resize_legacy", resize_src)
        bev_src = ast.unparse(selected_node("CenterViewWidget", "_resize_with_bev"))
        self.assertIn("layout_bev_screen", bev_src)
        self.assertIn("set_display_scale", bev_src)
        self.assertNotIn("make_theta_bev_map", bev_src)
        update_src = ast.unparse(selected_node("ThetaDriverUI", "update_frame"))
        self.assertIn("build_floor_bev_map", update_src)
        self.assertIn("draw_floor_bev", update_src)
        self.assertIn("set_bev_image(bev_view)", update_src)
        self.assertNotIn("self.bev_map", SOURCE)

    def test_hide_motion_label_option_and_hiding_in_init_ui(self):
        parser_node = ast.parse(SOURCE)
        found = []
        for item in ast.walk(parser_node):
            if not isinstance(item, ast.Call) or call_name(item) != "add_argument":
                continue
            if (item.args and isinstance(item.args[0], ast.Constant)
                    and item.args[0].value == "--hide-motion-label"):
                found.append(item)
        self.assertEqual(len(found), 1)
        keywords = {kw.arg: kw.value for kw in found[0].keywords}
        self.assertIsInstance(keywords.get("action"), ast.Constant)
        self.assertEqual(keywords["action"].value, "store_true")
        init_src = ast.unparse(selected_node("ThetaDriverUI", "init_ui"))
        self.assertIn("self.args.hide_motion_label", init_src)
        self.assertIn("self.motion_label.hide()", init_src)
        # The motion label must still be created/registered so update_frame
        # and intent logging keep working.
        self.assertIn("outer.addWidget(self.motion_label)", init_src)
        self.assertIn("self.motion_label.setTextFormat(Qt.PlainText)", init_src)


class FloorBevHelpersTests(unittest.TestCase):
    def params(self):
        return fb.floor_bev_params_from_dict({})

    def test_defaults_match_bird_eye_config(self):
        config = json.loads((ROOT / "src/bird_eye_config.json").read_text())
        params = fb.floor_bev_params_from_dict(config)
        for key in ("camera_height", "scale", "pitch_deg", "roll_deg", "yaw_deg",
                    "radius_scale", "front_cx_offset", "front_cy_offset",
                    "back_cx_offset", "back_cy_offset", "car_offset_x",
                    "car_offset_z", "bowl_curve", "backward_stretch"):
            self.assertEqual(params[key], float(config[key]), key)
        self.assertEqual(params["front_lens"], "left")

    def test_params_ignore_bad_values(self):
        params = fb.floor_bev_params_from_dict(
            {"scale": 0, "camera_height": True, "pitch_deg": float("nan"),
             "roll_deg": 3.5, "footprint_shape": "circle", "front_lens": "right"})
        self.assertEqual(params["scale"], fb.DEFAULTS["scale"])
        self.assertEqual(params["camera_height"], fb.DEFAULTS["camera_height"])
        self.assertEqual(params["pitch_deg"], fb.DEFAULTS["pitch_deg"])
        self.assertEqual(params["roll_deg"], 3.5)
        self.assertEqual(params["front_lens"], "right")

    def test_load_params_from_file_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bird_eye_config.json"
            path.write_text(json.dumps({"camera_height": 0.61, "scale": 0.01}))
            params = fb.load_floor_bev_params(path)
            self.assertEqual(params["camera_height"], 0.61)
            self.assertEqual(params["scale"], 0.01)
            defaults = fb.load_floor_bev_params(Path(tmp) / "missing.json")
            self.assertEqual(defaults, fb.DEFAULTS)

    def test_build_floor_bev_map_shapes_scale_and_center(self):
        map_x, map_y, scale = fb.build_floor_bev_map(1280, 720, 360, 432, self.params())
        self.assertEqual(map_x.shape, (432, 360))
        self.assertEqual(map_y.shape, (432, 360))
        self.assertEqual(map_x.dtype, np.float32)
        self.assertAlmostEqual(scale, 0.008 * 500 / 360, places=9)
        # Centre of the BEV looks at the floor near the vehicle centre: valid sample.
        self.assertGreaterEqual(float(map_x[216, 180]), 0.0)
        self.assertGreaterEqual(float(map_y[216, 180]), 0.0)
        # A point ahead of the robot samples the front (left) fisheye lens;
        # a point behind samples the back (right) lens.
        self.assertLess(float(map_x[216 - 20, 180]), 640.0)
        self.assertGreater(float(map_x[216 + 20, 180]), 640.0)

    def test_layout_bev_screen_bird_eye_style_no_overlap(self):
        sizes = [(1600, 690), (1650, 850), (1120, 720), (1920, 1080),
                 (1400, 900), (1600, 1200), (900, 700)]
        for width, height in sizes:
            with self.subTest(size=(width, height)):
                layout = fb.layout_bev_screen(
                    width, height, margin=8, gap=8, bev_frac=0.27,
                    dashboard_logical=(980, 380), default_dash_scale=0.663)
                bx, by, bw, bh = layout["bev"]
                vx, vy, vw, vh = layout["video"]
                dx, dy, dw, dh = layout["dashboard"]
                # BEV is the left column, smaller than bird_eye's main panel,
                # vertically centred in the widget.
                self.assertLess(bx + bw, vx)
                self.assertLessEqual(bw, max(160, int(width * 0.27)) + 2)
                self.assertAlmostEqual(bw / bh, 5.0 / 6.0, places=2)
                self.assertLessEqual(abs((by + bh / 2.0) - height / 2.0), 1.0)
                # Front view is 16:9 on top of the right column.
                self.assertAlmostEqual(vw / vh, 16.0 / 9.0, places=2)
                self.assertGreater(vw, 0)
                # Dashboard is below the front view, scaled down at most 0.663.
                self.assertGreater(dy, vy + vh)
                self.assertLessEqual(layout["dashboard_scale"], 0.663 + 1e-9)
                self.assertGreaterEqual(layout["dashboard_scale"], 0.45)
                self.assertEqual((dw, dh),
                                 (int(980 * layout["dashboard_scale"]),
                                  int(380 * layout["dashboard_scale"])))
                # Everything is inside the widget.
                for x, y, w, h in ((bx, by, bw, bh), (vx, vy, vw, vh),
                                   (dx, dy, dw, dh)):
                    self.assertGreaterEqual(x, 0)
                    self.assertGreaterEqual(y, 0)
                    self.assertLessEqual(x + w, width)
                    self.assertLessEqual(y + h, height)
                # No rectangle overlaps another.
                self.assertFalse(_overlap((bx, by, bw, bh), (vx, vy, vw, vh)))
                self.assertFalse(_overlap((bx, by, bw, bh), (dx, dy, dw, dh)))
                self.assertFalse(_overlap((vx, vy, vw, vh), (dx, dy, dw, dh)))

    def test_layout_bev_screen_enlarges_front_view(self):
        layout = fb.layout_bev_screen(1600, 690, margin=8, gap=8, bev_frac=0.27,
                                      dashboard_logical=(980, 380),
                                      default_dash_scale=0.663)
        vx, vy, vw, vh = layout["video"]
        # Previous layout at 1600x690: front view 755x425 (dashboard 649x251).
        self.assertGreater(vw, 800)
        self.assertGreater(vh, 440)
        self.assertLess(layout["dashboard"][3], 251)
        # BEV larger than the previous 22% layout but still smaller than
        # bird_eye.py's left panel (~40% of the width).
        self.assertEqual(layout["bev"][2], 432)
        self.assertLess(layout["bev"][2], int(1600 * 0.30))

    def test_draw_floor_bev_draws_robot_path_scale_and_cone(self):
        params = self.params()
        img = np.zeros((432, 360, 3), dtype=np.uint8)
        scale = 0.008 * 500 / 360
        path = [(0.05 * i, 0.0, 0.0) for i in range(1, 31)]
        cone = dict(left_m=0.18, forward_m=1.0, range_m=1.016, risk_level="CLEAR")
        out = fb.draw_floor_bev(img, params, scale, path_points=path, cone=cone,
                                risk_level="CLEAR")
        self.assertIs(out, img)
        self.assertGreater(int(img.sum()), 0)
        # Robot centre is drawn with the cyan footprint outline / dark fill.
        rx = int(round(180 + params["car_offset_x"] / scale))
        ry = int(round(216 - params["car_offset_z"] / scale))
        self.assertTrue(img[ry - 10:ry + 11, rx - 10:rx + 11].sum() > 0)
        # Cone marker is drawn at (left, forward) relative to the robot centre.
        px = int(round(rx - 0.18 / scale))
        py = int(round(ry - 1.0 / scale))
        patch = img[py - 10:py + 11, px - 10:px + 11]
        self.assertTrue(patch.sum() > 0)
        # Path band ahead of the robot changes pixels up-screen.
        self.assertTrue(img[ry - 80:ry - 40, rx - 10:rx + 10].sum() > 0)
        # Scale bar exists near the bottom-left.
        self.assertTrue(img[-20:-5, 0:40].sum() > 0)

    def test_draw_floor_bev_handles_empty_path_and_invalid_cone(self):
        img = np.zeros((240, 200, 3), dtype=np.uint8)
        scale = 0.008 * 500 / 200
        fb.draw_floor_bev(img, self.params(), scale, path_points=[],
                          cone=dict(left_m=float("nan"), forward_m=1.0))
        self.assertGreater(int(img.sum()), 0)
        # Path only, no cone.
        img2 = np.zeros((240, 200, 3), dtype=np.uint8)
        fb.draw_floor_bev(img2, self.params(), scale,
                          path_points=[(0.1, 0.0, 0.0), (0.2, 0.0, 0.0)])
        self.assertGreater(int(img2.sum()), 0)


class UpdateFrameBevTests(unittest.TestCase):
    def test_update_frame_builds_floor_bev_only_when_shown(self):
        tree = ast.parse(SOURCE)
        cls = next(n for n in tree.body
                   if isinstance(n, ast.ClassDef) and n.name == "ThetaDriverUI")
        node = next(n for n in cls.body
                    if isinstance(n, ast.FunctionDef) and n.name == "update_frame")
        scope = dict(cv2=cv2, math=math, np=np,
                     build_floor_bev_map=fb.build_floor_bev_map,
                     draw_floor_bev=fb.draw_floor_bev)
        exec(compile(ast.Module(body=[node], type_ignores=[]), "ui_tick", "exec"), scope)

        class Label:
            def width(self): return 360
            def height(self): return 432
            def isHidden(self): return False

        class Center:
            show_bev = True
            bev_label = Label()
            def __init__(self):
                self.front = None
                self.bev = None
            def set_front_image(self, image): self.front = image
            def set_bev_image(self, image): self.bev = image

        def fake_ui(show_bev):
            center = Center()
            center.show_bev = show_bev
            return SimpleNamespace(
                motion=None,
                args=SimpleNamespace(interpolation="linear"),
                server_thread=SimpleNamespace(
                    frame_lock=threading.Lock(),
                    latest_frame=np.zeros((720, 1280, 3), np.uint8)),
                front_map=(np.zeros((30, 40), np.float32),
                           np.zeros((30, 40), np.float32)),
                center_widget=center,
                _floor_bev_params=fb.floor_bev_params_from_dict({}),
                _floor_bev_state=None,
                in_w=1280, in_h=720, show_path=False,
                odom_node=SimpleNamespace(
                    predict_path_points=lambda **kwargs: []),
                cone_ffb_intent=None,
            )

        ui = fake_ui(True)
        scope["update_frame"](ui)
        self.assertIsNotNone(ui.center_widget.front)
        self.assertIsNotNone(ui.center_widget.bev)
        self.assertEqual(ui.center_widget.bev.shape, (432, 360, 3))
        self.assertEqual(ui._floor_bev_state[0], 360)
        self.assertEqual(ui._floor_bev_state[1], 432)

        hidden = fake_ui(False)
        scope["update_frame"](hidden)
        self.assertIsNotNone(hidden.center_widget.front)
        self.assertIsNone(hidden.center_widget.bev)
        self.assertIsNone(hidden._floor_bev_state)


if __name__ == "__main__":
    unittest.main()
