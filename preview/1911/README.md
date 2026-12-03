# 1911 / 21K finish preview

This opt-in package uses its own package ID and the original 2.0.1 meshes. The original UVs, morph targets and tipping are intact. The two PNG maps are original UV artwork. The gold rim and silver centre are a custom finish. The gold study follows the colour family of Sailor 1911 L Gold Trim 11-2021. The official marking guide shows both the earlier 1911/anchor and the later anchor layout. The reverse, feed and oblique highlights of an exact matching two-tone SKU have not been confirmed.

- [Sailor 1911 L Gold Trim](https://en.sailor.co.jp/product/11-2021/)
- [Sailor 1911 L Silver Trim](https://en.sailor.co.jp/product/11-2024/)
- [Official 21K marking guide](https://en.sailor.co.jp/news/20220520/)
- [Blender CPU comparison](1911-finish-review.jpg)

The candidate needs a compatible client renderer. Stock build 47 generates replacement material maps and does not read these two finish maps. Preview selection is the classic round nib with the Sailor 21K pattern and bicolor inlay. Custom inscriptions and artwork retain the stock renderer.

[Isolated preview manifest](https://raw.githubusercontent.com/ffeeka14-prog/huoyeben-stationery-ultra-mod/df8e939e146dc4345a5e63add8151dcd137eb675/preview/1911/manifest.json). Its eight download URLs are pinned and their sizes and SHA-256 hashes have been checked. [Original six-asset checksum manifest](https://raw.githubusercontent.com/ffeeka14-prog/huoyeben-stationery-ultra-mod/9559cd036a29aee930a6cb617a216ec30dcc2a8d/dist/manifest.json). To compare in a disposable installation, install 2.0.1 first, then subscribe to the preview. Remove only the preview package to return to 2.0.1.

Future production release requires client verification, explicit approval and a separately versioned 2.0.2 manifest retaining the production package ID. Test both upgrade and recovery on a disposable profile before rollout. For recovery after installation, publish 2.0.3 with the production package ID and the six original 2.0.1 assets and hashes, using download URLs pinned to 9559cd036a29aee930a6cb617a216ec30dcc2a8d. Restore the original logical paths and contributes mapping. A lower manifest version is rejected. Previous cache generations can be deleted after installation.
