"""Build the Ultra stationery package into a local output directory."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--main-root", type=Path, default=Path(os.environ.get(
    "HUOYEBEN_PLUS_ROOT", ROOT.parent / "huoyeben-plus")))
parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
parser.add_argument("--output", type=Path, default=ROOT / "build" / "ultra")
parser.add_argument("--folio-only", action="store_true")
parser.add_argument("--gltfpack", help="optional gltfpack executable for quantized Meshopt trials")
parser.add_argument("--node", default="node", help="Node.js executable for lossless Meshopt trials")
parser.add_argument("--meshopt-output", type=Path, help="directory for standalone compression trials")
args = parser.parse_args()
DIST = args.output.resolve()
if DIST == (ROOT / "dist").resolve():
    parser.error("Use a separate output directory to preserve the published assets")
if args.gltfpack and not args.meshopt_output:
    parser.error("--gltfpack requires --meshopt-output")
if args.meshopt_output and args.meshopt_output.resolve() in (DIST, (ROOT / "dist").resolve()):
    parser.error("Use a separate directory for the compressed models")
DIST.mkdir(parents=True, exist_ok=True)
scripts = args.main_root.resolve() / "scripts" / "assets"

for name in ("folio", "atelier", "retractable"):
    if args.folio_only and name != "folio":
        shutil.copyfile(ROOT / "dist" / f"{name}.glb", DIST / f"{name}.glb")
        continue
    profile = ["--profile", "ultra"] if name == "folio" else ["ultra"]
    subprocess.run(
        [args.blender, "-b", "--factory-startup", "--python-exit-code", "1",
         "-P", str(scripts / f"build_{name}.py"), "--", str(DIST), *profile],
        check=True,
    )

asset_files = (
    "folio-01.glb",
    "atelier.glb",
    "retractable.glb",
    "guilloche-normal-2k.png",
    "nib-metallurgy-normal-4k.png",
    "nib-metallurgy-roughness-4k.png",
)

assets_meta = []
total_bytes = 0
for fname in asset_files:
    fpath = DIST / fname
    data = fpath.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    sz = len(data)
    assert sz < 100 * 1024 * 1024, f"{fname} exceeds GitHub's single-file size limit"
    total_bytes += sz
    assets_meta.append({
        "path": f"ultra-stationery/{fname}",
        "file": fname,
        "sizeBytes": sz,
        "sha256": sha,
    })
    print(f"  -> {fname}: {sz / (1024 * 1024):.2f} MB (sha256={sha[:16]}...)")

manifest = {
    "schemaVersion": 1,
    "id": "pkg-github-ultra-stationery-3d",
    "title": "至臻精工 · 4K冲压金尖与高精度文具总成 (Ultra Nib v2)",
    "version": "2.0.1",
    "author": "ffeeka14-prog · GitHub Open Mod",
    "category": "model3d",
    "targetApp": "huoyeben-plus >= 0.2.1f",
    "license": "MIT AND CC0-1.0",
    "totalBytes": total_bytes,
    "totalMegabytes": round(total_bytes / (1024 * 1024), 2),
    "nibFeelCompatible": True,
    "assets": assets_meta,
    "contributes": {
        "models3d": {
            "folio-01.glb": "ultra-stationery/folio-01.glb",
            "atelier.glb": "ultra-stationery/atelier.glb",
            "retractable.glb": "ultra-stationery/retractable.glb",
            "alloyNormalMap": "ultra-stationery/guilloche-normal-2k.png",
            "nibNormalMap": "ultra-stationery/nib-metallurgy-normal-4k.png",
            "nibRoughnessMap": "ultra-stationery/nib-metallurgy-roughness-4k.png",
        }
    },
}
(DIST / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"TOTAL ULTRA v2.0.1 BUNDLE SIZE: {total_bytes / (1024 * 1024):.2f} MB")


# Keep the published catalog compatible with old loaders. The trials have no
# installable manifest and are intentionally written apart from all legacy files.
if args.meshopt_output:
    output = args.meshopt_output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in ("folio-01.glb", "atelier.glb", "retractable.glb"):
        original = DIST / name
        compressed = output / name
        if args.gltfpack:
            command = [args.gltfpack, "-i", str(original), "-o", str(compressed),
                       "-cc", "-ce", "ext", "-vp", "16", "-vt", "16", "-vn", "12",
                       "-kn", "-km", "-ke", "-kv"]
        else:
            command = [args.node, str(scripts / "pack-glb-meshopt.mjs"), str(original), str(compressed)]
        subprocess.run(command, check=True)
        print(f"{name}: {original.stat().st_size:,} → {compressed.stat().st_size:,} bytes")
