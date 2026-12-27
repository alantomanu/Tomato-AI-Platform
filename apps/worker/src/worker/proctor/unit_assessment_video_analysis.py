"""MediaPipe FaceLandmarker analysis of a unit-assessment session recording (server-side)."""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_tasks
from mediapipe.tasks.python import vision

logger = logging.getLogger(__name__)

# Normalized landmark index 1 ≈ nose tip in MediaPipe face landmarker topology.
_NOSE_TIP_IDX = 1
_GAZE_DEVIATION_RATIO_THRESHOLD = 0.40

# Percent-of-sampled-frames thresholds (tuned conservatively; adjust with ops data).
_MULTI_FACE_FAIL_PCT = 3.0
_ABSENT_REVIEW_PCT = 12.0
_GAZE_MINOR_PCT = 22.0


def verdict_from_video_frame_rates(
    *,
    face_absent_pct: float,
    multi_face_pct: float,
    gaze_deviation_pct: float,
) -> str:
    """Map frame-level rates to the same verdict vocabulary as client-side aggregates."""
    if multi_face_pct > _MULTI_FACE_FAIL_PCT:
        return "failed"
    if face_absent_pct > _ABSENT_REVIEW_PCT:
        return "review"
    if gaze_deviation_pct > _GAZE_MINOR_PCT:
        return "minor"
    return "clean"


def strictest_verdict(*verdicts: str) -> str:
    """Prefer the most severe outcome (failed > review > minor > clean > unverified)."""
    rank = {"failed": 4, "review": 3, "minor": 2, "clean": 1, "unverified": 0}
    return max(verdicts, key=lambda v: rank.get(v, 0))


def _gaze_deviation_ratio(landmarks: list[Any]) -> float:
    if len(landmarks) <= _NOSE_TIP_IDX:
        return 0.0
    xs = [float(lm.x) for lm in landmarks]
    ys = [float(lm.y) for lm in landmarks]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    w = max(max_x - min_x, 1e-6)
    h = max(max_y - min_y, 1e-6)
    nose = landmarks[_NOSE_TIP_IDX]
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    horiz = abs(float(nose.x) - cx) / w
    vert = abs(float(nose.y) - cy) / h
    return max(horiz, vert)


def analyze_recording_video_file(
    *,
    video_path: str | Path,
    model_asset_path: str | Path,
    max_samples: int = 400,
) -> dict[str, Any]:
    """
    Sample frames from a video file, run FaceLandmarker (VIDEO mode), return summary metrics.

    On failure (unreadable video, model error), returns a dict with ``ok: False`` and ``error``.
    """
    path = Path(video_path)
    model = Path(model_asset_path)
    if not model.is_file():
        return {
            "ok": False,
            "error": f"face landmarker model not found: {model}",
            "pipeline": "mediapipe_video_v1",
        }

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {
            "ok": False,
            "error": "opencv_could_not_open_video",
            "pipeline": "mediapipe_video_v1",
        }

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) or 25.0
    stride = 1
    if total_frames > 0 and total_frames > max_samples:
        stride = max(1, total_frames // max_samples)

    base_options = mp_tasks.BaseOptions(model_asset_path=str(model))
    options = vision.FaceLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_faces=4,
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
        min_tracking_confidence=0.5,
        output_face_blendshapes=False,
    )
    landmarker = vision.FaceLandmarker.create_from_options(options)

    sampled = 0
    no_face = 0
    multi_face = 0
    gaze_off = 0
    frame_idx = 0
    try:
        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break
            if frame_idx % stride != 0:
                frame_idx += 1
                continue

            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            timestamp_ms = int(frame_idx * 1000.0 / fps)
            result = landmarker.detect_for_video(mp_image, timestamp_ms)
            faces = result.face_landmarks
            n = len(faces)
            sampled += 1
            if n == 0:
                no_face += 1
            elif n > 1:
                multi_face += 1
            else:
                if _gaze_deviation_ratio(faces[0]) > _GAZE_DEVIATION_RATIO_THRESHOLD:
                    gaze_off += 1

            frame_idx += 1
    finally:
        cap.release()
        landmarker.close()

    if sampled == 0:
        return {
            "ok": False,
            "error": "no_frames_sampled",
            "pipeline": "mediapipe_video_v1",
            "totalFramesEstimate": total_frames,
        }

    absent_pct = 100.0 * no_face / sampled
    multi_pct = 100.0 * multi_face / sampled
    gaze_pct = 100.0 * gaze_off / sampled
    v_verdict = verdict_from_video_frame_rates(
        face_absent_pct=absent_pct,
        multi_face_pct=multi_pct,
        gaze_deviation_pct=gaze_pct,
    )

    return {
        "ok": True,
        "pipeline": "mediapipe_video_v1",
        "sampledFrames": sampled,
        "stride": stride,
        "totalFramesEstimate": total_frames,
        "faceAbsentPercent": round(absent_pct, 2),
        "multiFacePercent": round(multi_pct, 2),
        "gazeDeviationPercent": round(gaze_pct, 2),
        "videoVerdict": v_verdict,
    }


def analyze_recording_bytes(
    *,
    data: bytes,
    model_asset_path: str | Path,
    suffix: str = ".webm",
    max_samples: int = 400,
) -> dict[str, Any]:
    """Write ``data`` to a temp file and analyze (``.webm`` / ``.mp4`` depending on suffix)."""
    tmp: str | None = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=suffix, prefix="unit-assessment-rec-")
        os.close(fd)
        Path(tmp).write_bytes(data)
        return analyze_recording_video_file(
            video_path=tmp,
            model_asset_path=model_asset_path,
            max_samples=max_samples,
        )
    except OSError as exc:
        logger.warning("temp recording write failed: %s", exc)
        return {"ok": False, "error": f"os_error:{exc}", "pipeline": "mediapipe_video_v1"}
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
