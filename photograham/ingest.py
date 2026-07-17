"""Ingest Polycam raw capture zips: extract, decode HEIF, cull bad frames.

Zip layout (see wiki/Data-Formats.md): keyframes/images/<timestamp>.heif plus
optional keyframes/gravity/<timestamp>.json. Some exports contain 0-byte
*.HEIC entries which must be skipped.
"""

import json
import zipfile
from pathlib import Path

import numpy as np
import pillow_heif
from PIL import Image

pillow_heif.register_heif_opener()

_LAPLACIAN_NOTE = "variance of Laplacian; higher = sharper (Pech-Pacheco et al., ICPR 2000)"


def blur_score(gray: np.ndarray) -> float:
    """Variance of the 4-neighbour Laplacian. Higher = sharper."""
    g = gray.astype(np.float64)
    lap = -4.0 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def ingest(
    zip_path: str, output_dir: str, top: int = 0, max_edge: int = 0, progress=None
) -> dict:
    """Extract keyframe images from a Polycam raw zip into output_dir/images.

    - decodes HEIF/HEIC to JPEG named <timestamp>.jpg
    - skips zero-byte / undecodable entries
    - scores every frame for blur; with top>0 keeps only the N sharpest
    - writes manifest.json with per-frame scores and the skip list
    - progress(done, total) is called after each archive entry, when given
    Returns {"kept": int, "skipped": int}.
    """
    out = Path(output_dir)
    img_dir = out / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    frames = []
    skipped = []
    with zipfile.ZipFile(zip_path) as z:
        entries = [
            e
            for e in z.infolist()
            if e.filename.startswith("keyframes/images/")
            and e.filename.lower().endswith((".heif", ".heic", ".jpg", ".jpeg", ".png"))
        ]
        for i, e in enumerate(entries):
            if progress:
                progress(i + 1, len(entries))
            name = Path(e.filename).name
            if e.file_size == 0:
                skipped.append({"name": name, "reason": "zero-byte"})
                continue
            try:
                with z.open(e) as fh:
                    img = Image.open(fh)
                    img.load()
            except Exception as exc:  # undecodable frame — record and move on
                skipped.append({"name": name, "reason": f"decode-error: {exc}"})
                continue
            if img.mode != "RGB":
                img = img.convert("RGB")
            if max_edge and max(img.size) > max_edge:
                img.thumbnail((max_edge, max_edge))
            stem = Path(name).stem
            gray = np.asarray(img.convert("L"))
            frames.append({"stem": stem, "img": img, "blur_score": blur_score(gray)})

    # numeric timestamp order when possible, lexical otherwise
    def _key(f):
        try:
            return (0, int(f["stem"]))
        except ValueError:
            return (1, f["stem"])

    frames.sort(key=_key)

    if top and top < len(frames):
        keep_stems = {
            f["stem"] for f in sorted(frames, key=lambda f: f["blur_score"], reverse=True)[:top]
        }
        culled = [f for f in frames if f["stem"] not in keep_stems]
        skipped.extend({"name": f["stem"], "reason": "blur-cull"} for f in culled)
        frames = [f for f in frames if f["stem"] in keep_stems]

    # ordinal zero-padded names: COLMAP's sequential matcher orders images
    # lexicographically, and Polycam's variable-length timestamp names would
    # scramble the capture sequence (observed: 60-image capture collapsing to
    # a 2-image reconstruction)
    manifest_frames = []
    for i, f in enumerate(frames):
        jpg_name = f"f{i:05d}.jpg"
        f["img"].save(img_dir / jpg_name, quality=95)
        manifest_frames.append(
            {"name": jpg_name, "source": f["stem"], "blur_score": f["blur_score"]}
        )

    manifest = {
        "source_zip": str(zip_path),
        "blur_metric": _LAPLACIAN_NOTE,
        "frames": manifest_frames,
        "skipped": skipped,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return {"kept": len(manifest_frames), "skipped": len(skipped)}
