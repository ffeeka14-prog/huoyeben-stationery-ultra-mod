# 活页本+ · 高精度文具材质包 2.0.1

在活页本+ 的「创意工坊 → 外观」中打开文具材质包，选择安装或更新。客户端从本仓库的 `dist/manifest.json` 读取版本，并按 SHA-256 校验下载的文件。完整资源共 73.88 MiB。

## 本次更新

- 调整金尖肩部的收束和弧面、中央切缝及 3776 的心形透气孔。两张 4096 × 2048 贴图分别控制细拉丝的方向感和抛光表面的反射。
- 为经典母型增加 Pelikan M800、Sailor 1911 和 Pilot 15 号尖的独立轮廓，配合 0.2.2a 工作台的选款、雕花和双色镀层使用。
- 已装 0.2.1f 的用户可通过工坊更新基础模型与材质。五款笔尖的新版铭文、灯光与选款显示需要活页本+ 0.2.2a。

资源还包括笔杆玑镂法线、书斋文具和按动笔模型。各文件的大小与校验值见 [资源清单](dist/manifest.json)。

## 重新构建

准备 Blender 5.2 和主项目的 `scripts/assets`，按本机目录设置 `scripts/generate_ultra_pack.py` 中的 Blender 和素材路径，再运行 `python scripts/generate_ultra_pack.py`。

构建脚本采用 MIT 许可，生成的模型和贴图采用 CC0-1.0 许可。

## Local builds

Use Blender and a sibling checkout of `huoyeben-plus` with the `--profile ultra` builder.

```sh
python scripts/generate_ultra_pack.py --main-root ../huoyeben-plus --blender blender
```

The generated legacy-compatible files and SHA-256 manifest go to `build/ultra` by default. To generate separate lossless Meshopt trials, install the main repository's Node dependencies and pass `--meshopt-output build/meshopt`. Passing `--gltfpack` selects the optional quantized trial. The trial directory has no installable manifest.
