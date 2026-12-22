#!/usr/bin/env python3
"""Person masks for evalfx: which pixels are the speaker, per analysis frame, so the eval measures the graphics and
not the speaker's own movement. Runs in the MediaPipe venv (models.mp_python()), pose landmarker with segmentation.

Run: <mp python> pipeline/evalfx_mask.py <video> <start> <end> <fps> <w> <h> <out.npy> <pose model>
"""
import subprocess
import sys

import numpy as np


def main():
    path, a, b, fps, w, h, out, model = sys.argv[1:9]
    a, b, fps, w, h = float(a), float(b), int(fps), int(w), int(h)
    import mediapipe as mp
    fit = f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", path, "-t", f"{b - a:.3f}", "-vf", fit,
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8)
    n = frames.size // (w * h * 3)
    frames = frames[:n * w * h * 3].reshape(n, h, w, 3)
    opts = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model), running_mode=mp.tasks.vision.RunningMode.IMAGE,
        output_segmentation_masks=True, num_poses=2)
    masks = np.zeros((n, h, w), np.uint8)
    with mp.tasks.vision.PoseLandmarker.create_from_options(opts) as lm:
        for i in range(n):
            r = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(frames[i])))
            for m in (r.segmentation_masks or []):
                masks[i] |= (m.numpy_view()[:, :, 0] if m.numpy_view().ndim == 3 else m.numpy_view()) > 0.5
    np.save(out, masks)


if __name__ == "__main__":
    main()
