"""Bird's-eye floor projection for the RTC receiver UI (ported from bird_eye.py).

The RTC receiver used to show a circular 180-degree fisheye BEV.  This module
provides the calibrated top-down floor projection that bird_eye.py displays on
its left panel: the same projection map, vehicle footprint, guide seams,
predicted path and scale bar, plus a cone marker from the motion/intent log.

Pure OpenCV/NumPy/math; no ROS or Qt imports so it can be unit tested.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np

BEV_BASE_W = 500
BEV_BASE_H = 600
BEV_ASPECT = BEV_BASE_W / BEV_BASE_H

# Defaults match src/bird_eye_config.json (the calibration used by bird_eye.py).
DEFAULTS = dict(
    camera_height=0.58, scale=0.008, pitch_deg=1.0, roll_deg=2.0, yaw_deg=0.0,
    radius_scale=0.86, front_cx_offset=-80.0, front_cy_offset=-21.0,
    back_cx_offset=82.0, back_cy_offset=-18.0,
    car_offset_x=0.05, car_offset_z=0.09,
    car_width=0.354, car_length=0.354, footprint_shape="circle",
    bowl_curve=0.2, forward_stretch=0.0, backward_stretch=0.14,
    front_lens="left",
)
_NUMERIC_KEYS = tuple(k for k, v in DEFAULTS.items() if isinstance(v, (int, float)))
_TEXT_KEYS = ("footprint_shape", "front_lens")


def floor_bev_params_from_dict(data):
    """Merge a bird_eye_config.json dict onto the BEV defaults."""
    params = dict(DEFAULTS)
    if not isinstance(data, dict):
        return params
    for key in _NUMERIC_KEYS:
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if not math.isfinite(float(value)):
            continue
        value = float(value)
        if key in ("scale", "camera_height", "radius_scale", "car_width", "car_length") and value <= 0:
            continue
        params[key] = value
    for key in _TEXT_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value in ("circle", "rectangle", "left", "right"):
            params[key] = value
    return params


def load_floor_bev_params(path=None):
    """Load BEV parameters from a JSON file; missing/invalid file -> defaults."""
    if path is None:
        return floor_bev_params_from_dict({})
    try:
        with open(Path(path), "r", encoding="utf-8") as stream:
            return floor_bev_params_from_dict(json.load(stream))
    except (OSError, ValueError):
        return floor_bev_params_from_dict({})


def make_floor_projection_map(
    in_w, in_h,
    out_w, out_h,
    camera_height,
    scale,
    pitch_deg,
    roll_deg,
    yaw_deg,
    radius_scale,
    front_cx_offset,
    front_cy_offset,
    back_cx_offset,
    back_cy_offset,
    bowl_curve=0.0,
    front_lens="left",
    camera_offset_x=0.0,
    camera_offset_z=0.0,
    forward_stretch=0.0,
    backward_stretch=0.0
):
    """Maps for cv2.remap projecting a dual-fisheye image onto a floor plane.

    Same geometry as bird_eye.make_floor_projection_map (2026-12-22 HEAD).
    +x on the BEV is right, +z (screen up) is forward from the camera.
    """
    radius = min(in_w / 4.0, in_h / 2.0) * radius_scale
    cy_base = in_h / 2.0

    if front_lens == "left":
        front_cx_base = in_w * 0.3125
        back_cx_base = in_w * 0.6875
    else:
        front_cx_base = in_w * 0.6875
        back_cx_base = in_w * 0.3125

    front_cx = front_cx_base + front_cx_offset
    front_cy = cy_base + front_cy_offset
    back_cx = back_cx_base + back_cx_offset
    back_cy = cy_base + back_cy_offset

    xs, ys = np.meshgrid(np.arange(out_w), np.arange(out_h))
    X_w_cam = (xs - out_w / 2.0) * scale - camera_offset_x
    Z_w_cam = (out_h / 2.0 - ys) * scale - camera_offset_z

    if forward_stretch > 0.0:
        forward_mask = Z_w_cam > 0.0
        factor = 1.0 + forward_stretch * Z_w_cam
        X_w_cam = np.where(forward_mask, X_w_cam * factor, X_w_cam)
        Z_w_cam = np.where(forward_mask, Z_w_cam * factor, Z_w_cam)

    if backward_stretch > 0.0:
        backward_mask = Z_w_cam < 0.0
        factor = 1.0 + backward_stretch * (-Z_w_cam)
        X_w_cam = np.where(backward_mask, X_w_cam * factor, X_w_cam)
        Z_w_cam = np.where(backward_mask, Z_w_cam * factor, Z_w_cam)

    if bowl_curve > 0.0:
        d = np.sqrt(1.6 * X_w_cam * X_w_cam + 0.6 * Z_w_cam * Z_w_cam)
        Y_w = -camera_height * np.exp(-bowl_curve * d)
    else:
        Y_w = -np.ones_like(X_w_cam) * camera_height

    X_w = X_w_cam
    Z_w = Z_w_cam

    yaw = np.deg2rad(yaw_deg)
    pitch = np.deg2rad(pitch_deg)
    roll = np.deg2rad(roll_deg)

    x1 = X_w * np.cos(yaw) + Z_w * np.sin(yaw)
    y1 = Y_w
    z1 = -X_w * np.sin(yaw) + Z_w * np.cos(yaw)

    x2 = x1
    y2 = y1 * np.cos(pitch) - z1 * np.sin(pitch)
    z2 = y1 * np.sin(pitch) + z1 * np.cos(pitch)

    x_c = x2 * np.cos(roll) - y2 * np.sin(roll)
    y_c = x2 * np.sin(roll) + y2 * np.cos(roll)
    z_c = z2

    norm = np.sqrt(x_c * x_c + y_c * y_c + z_c * z_c)
    norm = np.where(norm < 1e-6, 1.0, norm)
    x_u = x_c / norm
    y_u = y_c / norm
    z_u = z_c / norm

    use_front = z_u >= 0.0
    cx = np.where(use_front, front_cx, back_cx)
    cy = np.where(use_front, front_cy, back_cy)

    lens_x = np.where(use_front, x_u, -x_u)
    lens_y = y_u
    lens_z = np.clip(np.where(use_front, z_u, -z_u), -1.0, 1.0)

    lens_theta = np.arccos(lens_z)
    sin_lens_theta = np.sin(lens_theta)
    r = radius * lens_theta / (np.pi / 2.0)

    map_dx = np.zeros_like(lens_theta)
    map_dy = np.zeros_like(lens_theta)
    valid = sin_lens_theta > 1e-6
    map_dx[valid] = r[valid] * (lens_x[valid] / sin_lens_theta[valid])
    map_dy[valid] = -r[valid] * (lens_y[valid] / sin_lens_theta[valid])

    map_x = cx + map_dx
    map_y = cy + map_dy

    invalid = lens_theta > (np.pi / 2.0)
    map_x[invalid] = -1
    map_y[invalid] = -1
    return map_x.astype(np.float32), map_y.astype(np.float32)


def build_floor_bev_map(in_w, in_h, out_w, out_h, params):
    """Return (map_x, map_y, scale_out) for an out_w x out_h floor BEV.

    The physical area of the reference 500x600 map at params["scale"] is kept,
    so scale_out = params["scale"] * BEV_BASE_W / out_w (m per pixel).
    """
    out_w = int(out_w)
    out_h = int(out_h)
    if out_w < 16 or out_h < 16:
        raise ValueError("BEV output size too small")
    params = floor_bev_params_from_dict(params)
    scale_out = float(params["scale"]) * BEV_BASE_W / float(out_w)
    map_x, map_y = make_floor_projection_map(
        in_w, in_h, out_w, out_h,
        camera_height=params["camera_height"],
        scale=scale_out,
        pitch_deg=params["pitch_deg"],
        roll_deg=params["roll_deg"],
        yaw_deg=params["yaw_deg"],
        radius_scale=params["radius_scale"],
        front_cx_offset=params["front_cx_offset"],
        front_cy_offset=params["front_cy_offset"],
        back_cx_offset=params["back_cx_offset"],
        back_cy_offset=params["back_cy_offset"],
        bowl_curve=params.get("bowl_curve", 0.0),
        front_lens=params.get("front_lens", "left"),
        camera_offset_x=params.get("car_offset_x", 0.0),
        camera_offset_z=params.get("car_offset_z", 0.0),
        forward_stretch=params.get("forward_stretch", 0.0),
        backward_stretch=params.get("backward_stretch", 0.0),
    )
    return map_x, map_y, scale_out


def _fill_box(img, x0, y0, x1, y1, color, alpha):
    """Alpha-blend a filled rectangle on img (used for text backgrounds)."""
    h, w = img.shape[:2]
    x0, x1 = max(0, int(x0)), min(w, int(x1))
    y0, y1 = max(0, int(y0)), min(h, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    region = img[y0:y1, x0:x1]
    overlay = np.empty_like(region)
    overlay[:] = color
    cv2.addWeighted(overlay, alpha, region, 1.0 - alpha, 0, dst=region)


def draw_floor_bev(bev_img, params, scale, *, path_points=(), cone=None,
                   risk_level="CLEAR"):
    """Draw the bird_eye-style overlays on a floor-projected BEV image.

    bev_img: BGR image (out_h, out_w, 3), modified in place and returned.
    params:  BEV params (floor_bev_params_from_dict).
    scale:   metres per pixel for this image (from build_floor_bev_map).
    path_points: iterable of (x_forward_m, y_left_m, yaw_rad).
    cone: optional dict with left_m (+left), forward_m, range_m, risk_level.
    """
    if bev_img is None or bev_img.size == 0:
        return bev_img
    params = floor_bev_params_from_dict(params)
    h, w = bev_img.shape[:2]
    center_x = w // 2
    center_y = h // 2
    scale = max(float(scale), 1e-6)

    car_w = float(params["car_width"])
    car_l = float(params["car_length"])
    half_w_px = max(2, int(round(car_w / (2.0 * scale))))
    half_l_px = max(2, int(round(car_l / (2.0 * scale))))
    rx = int(round(center_x + float(params["car_offset_x"]) / scale))
    ry = int(round(center_y - float(params["car_offset_z"]) / scale))

    # 1. Diagonal AVM seam lines (same as bird_eye.draw_bev_overlays).
    for cx, cy in ((-half_w_px, -half_l_px), (half_w_px, -half_l_px),
                   (-half_w_px, half_l_px), (half_w_px, half_l_px)):
        sx, sy = center_x + cx, center_y + cy
        d = math.hypot(cx, cy)
        if d > 0:
            ex = int(sx + cx / d * 500)
            ey = int(sy + cy / d * 500)
            cv2.line(bev_img, (sx, sy), (ex, ey), (100, 100, 100), 1, cv2.LINE_AA)

    # 2. Predicted path band (translucent, coloured by risk level).
    risk_upper = str(risk_level or "CLEAR").upper()
    path_colors = {
        "CLEAR": (240, 110, 0),
        "PATH": (0, 200, 255),
        "WARNING": (0, 140, 255),
        "CRITICAL": (0, 0, 255),
        "WARNING_HOLD": (0, 190, 255),
        "UNKNOWN": (160, 160, 160),
    }
    points = [(0.0, 0.0, 0.0)] + list(path_points or ())
    if len(points) >= 2:
        half_path = car_w / 2.0
        left_pts, right_pts = [], []
        for x, y, yaw in points:
            x_l = x - half_path * math.sin(yaw)
            y_l = y + half_path * math.cos(yaw)
            x_r = x + half_path * math.sin(yaw)
            y_r = y - half_path * math.cos(yaw)
            left_pts.append((int(rx - y_l / scale), int(ry - x_l / scale)))
            right_pts.append((int(rx - y_r / scale), int(ry - x_r / scale)))
        poly = left_pts + list(reversed(right_pts))
        pts = np.array(poly, dtype=np.int32).reshape((-1, 1, 2))
        overlay = bev_img.copy()
        cv2.fillPoly(overlay, [pts], color=path_colors.get(risk_upper, path_colors["CLEAR"]))
        cv2.addWeighted(overlay, 0.55, bev_img, 0.45, 0, dst=bev_img)

    # 3. Vehicle footprint (Kobuki circle, LEDs, direction arrow) + centre cross.
    footprint = params.get("footprint_shape", "circle")
    wheel_w = max(2, int(half_w_px * 0.15))
    wheel_h = max(4, int(half_l_px * 0.5))
    if footprint == "circle":
        cv2.circle(bev_img, (rx, ry), half_w_px, (45, 45, 48), -1)
        cv2.circle(bev_img, (rx, ry), half_w_px, (0, 229, 255), 2, cv2.LINE_AA)
        cv2.rectangle(bev_img, (rx - half_w_px + 2, ry - wheel_h // 2),
                      (rx - half_w_px + 2 + wheel_w, ry + wheel_h // 2), (20, 20, 20), -1)
        cv2.rectangle(bev_img, (rx + half_w_px - 2 - wheel_w, ry - wheel_h // 2),
                      (rx + half_w_px - 2, ry + wheel_h // 2), (20, 20, 20), -1)
        cv2.ellipse(bev_img, (rx, ry), (half_w_px, half_l_px), 0, 200, 340,
                    (80, 80, 85), 4, cv2.LINE_AA)
    else:
        cv2.rectangle(bev_img, (rx - half_w_px, ry - half_l_px),
                      (rx + half_w_px, ry + half_l_px), (45, 45, 48), -1)
        cv2.rectangle(bev_img, (rx - half_w_px, ry - half_l_px),
                      (rx + half_w_px, ry + half_l_px), (0, 229, 255), 2, cv2.LINE_AA)
        cv2.line(bev_img, (rx - half_w_px, ry - half_l_px),
                 (rx + half_w_px, ry - half_l_px), (80, 80, 85), 4, cv2.LINE_AA)

    led_r = max(2, int(half_w_px * 0.18))
    led_offset = int(half_w_px * 0.5)
    led_y = ry - half_l_px + max(4, int(half_l_px * 0.15))
    cv2.circle(bev_img, (rx - led_offset, led_y), led_r, (0, 255, 0), -1, cv2.LINE_AA)
    cv2.circle(bev_img, (rx + led_offset, led_y), led_r, (0, 255, 0), -1, cv2.LINE_AA)

    arrow_w = max(2, int(half_w_px * 0.25))
    arrow_h = max(3, int(half_l_px * 0.35))
    arrow_top = ry - half_l_px + max(4, int(half_l_px * 0.45))
    arrow = np.array([[rx, arrow_top],
                      [rx - arrow_w, arrow_top + arrow_h],
                      [rx + arrow_w, arrow_top + arrow_h]], dtype=np.int32)
    cv2.fillPoly(bev_img, [arrow], (0, 229, 255))

    cv2.drawMarker(bev_img, (center_x, center_y), (0, 0, 255),
                   cv2.MARKER_CROSS, markerSize=12, thickness=1, line_type=cv2.LINE_AA)

    # 4. Labels: title, scale bar and optional cone marker.
    font = 0.45 if w >= 320 else (0.36 if w >= 220 else 0.30)
    title = "TOP-DOWN FLOOR VIEW"
    (tw, th), _ = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, font, 1)
    ty = th + 8
    _fill_box(bev_img, 4, 3, tw + 12, ty + 5, (10, 10, 10), 0.5)
    cv2.putText(bev_img, title, (8, ty), cv2.FONT_HERSHEY_SIMPLEX, font,
                (0, 229, 255), 1, cv2.LINE_AA)

    bar_len = int(round(0.5 / scale))
    if bar_len >= 8:
        x0, y0 = 10, h - 12
        cv2.line(bev_img, (x0, y0), (x0 + bar_len, y0), (235, 235, 235), 2, cv2.LINE_AA)
        cv2.line(bev_img, (x0, y0 - 4), (x0, y0 + 4), (235, 235, 235), 1, cv2.LINE_AA)
        cv2.line(bev_img, (x0 + bar_len, y0 - 4), (x0 + bar_len, y0 + 4),
                 (235, 235, 235), 1, cv2.LINE_AA)
        label = "0.5 m"
        (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font * 0.85, 1)
        ly = max(lh + 6, y0 - 8)
        _fill_box(bev_img, x0 - 4, ly - lh - 4, x0 + max(bar_len, lw) + 6, y0 + 5,
                  (10, 10, 10), 0.45)
        cv2.putText(bev_img, label, (x0, ly), cv2.FONT_HERSHEY_SIMPLEX, font * 0.85,
                    (235, 235, 235), 1, cv2.LINE_AA)

    if isinstance(cone, dict):
        left_m = cone.get("left_m")
        forward_m = cone.get("forward_m")
        range_m = cone.get("range_m")
        if (isinstance(left_m, (int, float)) and math.isfinite(left_m)
                and isinstance(forward_m, (int, float)) and math.isfinite(forward_m)):
            px = int(round(rx - float(left_m) / scale))
            py = int(round(ry - float(forward_m) / scale))
            if 0 <= px < w and 0 <= py < h:
                cone_risk = str(cone.get("risk_level") or risk_upper).upper()
                cone_color = {
                    "WARNING": (0, 140, 255),
                    "CRITICAL": (0, 0, 255),
                    "UNKNOWN": (160, 160, 160),
                }.get(cone_risk, (0, 165, 255))
                cv2.circle(bev_img, (px, py), 8, cone_color, 1, cv2.LINE_AA)
                cv2.drawMarker(bev_img, (px, py), cone_color, cv2.MARKER_CROSS,
                               markerSize=16, thickness=2, line_type=cv2.LINE_AA)
                label = f"CONE fwd={float(forward_m):.2f}m left={float(left_m):+.2f}m"
                extra = None
                if isinstance(range_m, (int, float)) and math.isfinite(range_m):
                    extra = f"range={float(range_m):.2f}m {cone_risk}"
                (cw, ch), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font, 1)
                tx = max(4, min(w - cw - 4, px - cw // 2))
                line_gap = max(11, int(ch * 1.45))
                block_h = ch + (line_gap if extra is not None else 0)
                ty_text = py - 12 - block_h
                if ty_text < 8:
                    ty_text = min(h - 6 - block_h, py + 18 + ch)
                ty_text = max(ch + 4, ty_text)
                if extra is not None:
                    (ew, eh), _ = cv2.getTextSize(extra, cv2.FONT_HERSHEY_SIMPLEX, font * 0.9, 1)
                    _fill_box(bev_img, tx - 3, ty_text - ch - 3,
                              tx + max(cw, ew) + 5, ty_text + line_gap + eh + 5,
                              (10, 10, 10), 0.5)
                else:
                    _fill_box(bev_img, tx - 3, ty_text - ch - 3,
                              tx + cw + 5, ty_text + 4, (10, 10, 10), 0.5)
                cv2.putText(bev_img, label, (tx, ty_text), cv2.FONT_HERSHEY_SIMPLEX,
                            font, cone_color, 1, cv2.LINE_AA)
                if extra is not None:
                    cv2.putText(bev_img, extra, (tx, ty_text + line_gap),
                                cv2.FONT_HERSHEY_SIMPLEX, font * 0.9, cone_color,
                                1, cv2.LINE_AA)
    return bev_img


def layout_bev_screen(width, height, *, margin=8, gap=8, bev_frac=0.27,
                      min_bev_w=160, dashboard_logical=(980, 380),
                      default_dash_scale=0.663, dash_height_frac=0.30,
                      min_dash_scale=0.45):
    """Bird_eye-style receiver layout with a smaller BEV and larger front view.

    Left column: floor-projection BEV (aspect 5:6, about ``bev_frac`` of the
    width, vertically centred in the column). Right column: front view (16:9)
    on top and the dashboard meters below it (where bird_eye.py shows the raw
    dual-fisheye panel).
    The dashboard is scaled down (at most ``dash_height_frac`` of the height)
    so the front view gets more vertical space.

    Returns dict(bev=(x,y,w,h), video=(x,y,w,h), dashboard=(x,y,w,h),
                 dashboard_scale=s). No rectangles overlap each other.
    """
    width = int(width)
    height = int(height)
    content_h = max(1, height - 2 * margin)

    # 1. BEV left column (aspect 5:6), capped by the available height.
    bev_w = int(round(width * float(bev_frac)))
    bev_w = max(1, min(bev_w, int(content_h * BEV_ASPECT)))
    if bev_w < min_bev_w and content_h * BEV_ASPECT >= min_bev_w:
        bev_w = min_bev_w
    bev_h = max(1, int(round(bev_w / BEV_ASPECT)))
    if bev_h > content_h:
        bev_h = content_h
        bev_w = max(1, int(round(bev_h * BEV_ASPECT)))
    bev_y = margin + max(0, (content_h - bev_h) // 2)
    bev = (margin, int(bev_y), bev_w, bev_h)

    right_x = margin + bev_w + gap
    right_w = max(1, width - margin - right_x)

    # 2. Dashboard: bottom-right area, scaled to leave room for the front view.
    lw, lh = float(dashboard_logical[0]), float(dashboard_logical[1])
    target_h = min(lh * default_dash_scale, dash_height_frac * content_h)
    scale = min(default_dash_scale, max(min_dash_scale, target_h / lh))
    dash_w = max(1, int(lw * scale))
    dash_h = max(1, int(lh * scale))
    if dash_w > right_w:
        scale = max(0.2, right_w / lw)
        dash_w = max(1, int(lw * scale))
        dash_h = max(1, int(lh * scale))

    # 3. Front view (16:9) on top of the right column.
    avail_front_h = max(1, content_h - dash_h - gap)
    front_w = min(right_w, int(avail_front_h * 16.0 / 9.0))
    front_h = max(1, int(round(front_w * 9.0 / 16.0)))
    front_x = right_x + (right_w - front_w) // 2
    front_y = margin
    video = (int(front_x), int(front_y), int(front_w), int(front_h))

    # 4. Dashboard below the front view, centred in the right column.
    dash_x = right_x + (right_w - dash_w) // 2
    dash_y = min(height - margin - dash_h, front_y + front_h + gap)
    dash_y = max(margin, dash_y)
    dashboard = (int(dash_x), int(dash_y), int(dash_w), int(dash_h))
    return dict(bev=bev, video=video, dashboard=dashboard,
                dashboard_scale=float(scale))
