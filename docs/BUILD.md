# Ultra 2.6 制作与验收

[使用和下载](../README.md) · [主包清单](../dist/manifest.json)

## 发布边界

| 内容 | 格式与标识 | 体积 |
| --- | --- | --- |
| Ultra 2.6.0 | 原地址 `main/dist`，ID 为 `pkg-github-ultra-stationery-3d`，文具协议 1 | 24 项共 29,536,731 字节 |
| 飞羽 1.0.0 | `HYMOD001`，ID 为 `ultra-aviary`，文具协议 2 | 7,581,319 字节，含头部和清单 |
| 离线刻字工具 | 单个 HTML，内含七款笔帽的基础几何和本地生成器 | 2,515,821 字节 |

主包保留原有 6 个资源位置和 18 个材质 ID。模型和贴图逐项校验 SHA-256。第一版文具协议通过 `contributes.stationery.bodies` 选择模型内的笔身变体。Build 67 不接受第二版独立零件字段。飞羽使用独立 ID 以免影响主包检查更新。安装飞羽无须替换主包地址。个人笔帽根据几何生成内容 ID，多个不同刻字可并存。

| 文件 | SHA-256 |
| --- | --- |
| `dist/manifest.json` | `d08ec21e63d51758760c5fe36a074d568f7f32cd97378cc340ac4bb4eae2e9d7` |
| `accessories/Ultra-Aviary-1.0.0.hymod` | `ead8a8699c601cb8263ab5eb971158216ce1a1324c228851c080c375d9a7d060` |
| `accessories/Folio-Engraving.html` | `bebd816676f957d4094950c1ee22a10e2197f95b7ec0c942a1b9b68673fa5ac7` |
| `accessories/Folio-Engraving-2.6.zip` | `cdfb1ff990439dc2277a2cb33249bea33c4baae623fe3014dda0363cd4379b0f` |

## 建模和二次制作

- `scripts/editions26.py` 控制原配母型轮廓、新笔杆及配套的帽壳、握位、连接面。新款同时生成主包的笔杆变体和独立组件。用 `scripts/finials26.py` 制作天冠。
- `scripts/birdwork.py` 建立喙、羽片、夹脚、弹片和夹座。`scripts/metallic26.py` 把小比例纹饰装到原配件上。`scripts/part_lod.mjs` 对可简化的独立零件按属性和边界进行减面，保留雨燕的镂空轮廓。
- `scripts/hallmark26.py` 将刻款沿帽环与握位细环展开，再沿半径加工字槽。两圈名义宽度分别约 1.98 mm 和 1.06 mm。`scripts/inscription/` 负责个人刻字。HTML 只包含本地脚本，不加载外部字体，预览和导出的环面共用顶点。
- `scripts/veneer26.py` 按工作台采样尺寸生成 512 × 256 无缝贴图。`scripts/lapping.py` 生成玑镂微纹与笔尖金属细节。4K 资源继续使用主程序提供的 2K 回退。`scripts/ribbon26.py` 控制尖片和笔舌，`scripts/pencils26.py`、`scripts/fibres26.py` 处理其他文具。
- Blender 的 01 工程场景和 02 布光场景保留原始数据。03 至 06 是四个整笔装配场景，每款附六台相机。打开「接口基准」查看定位。主工程与整笔共用网格。Blender 配色方便建模，运行时最终效果由工作台渲染。

以下均为标称坐标，单位为毫米。glTF 内使用米。笔尖位于 X = 0，正 X 朝笔尾，glTF 的正 Y 朝笔夹，导入 Blender 后正 Z 朝笔夹。独立组件按装配坐标导出，保存前核对局部变换。

| 零件 | 沿 X 的连接位置 | 注意事项 |
| --- | --- | --- |
| 笔杆 | 49 | 图案区 52–98 |
| 握位 | 49 | 按棱窗、流线、圆顶分别匹配内孔与笔尖 |
| 笔帽 | 99.8 | 图案区 106–157 |
| 笔夹 | 157 | 检查根部、弓高、夹脚接触面 |
| 天冠 | 161.6 | 同时检查上表面和安装座 |

独立 GLB 的壳体与金属件分成两个角色，`shell` 使用部件材质，`trim` 跟随装饰金属。单个零件限制在 60,000 三角面以内。发布时同步生成清单和资源，避免手工替换已校验的 GLB。

## 重建

在含历史记录的本仓库根目录执行。需要安装依赖的活页本+ Build 69 主程序源码，用于共享 Meshopt 打包器及加载器测试。设置 `HOST` 为主程序源码绝对路径。验证环境使用 Python 3.12、NumPy 2.3.5、SciPy 1.17、Pillow 13、VTK 9、Node 24 和 Blender 4.3.2。使用同一构建环境重复生成，主包、飞羽和离线工具逐字节一致。换用其他数值库或图像编解码库时应重新核对哈希。

```sh
set -eu
: "${HOST:?set HOST to the host source directory}"
work=$(mktemp -d)
mkdir "$work/22" "$work/25"
git archive 2c88cc9ca9efc76c1eaccc540d9cef469f1ee873 dist | tar -x -C "$work/22"
git archive 9e39334649bc0e14ee9afe923bd3b7fbb3658313 dist | tar -x -C "$work/25"
export OPENBLAS_NUM_THREADS=1
v="$work/26"
python3 -B scripts/lapidary.py "$work/25/dist" "$v" "$HOST"
python3 -B scripts/clip_pack.py "$v/aviary" "$HOST"
python3 -B scripts/engraving_studio.py "$v/stock" "$v/Folio-Engraving.html"
python3 -B scripts/check_lapidary.py "$work/22/dist" "$work/25/dist" "$v"
python3 -B scripts/check_fit.py "$v/stock"
python3 -B scripts/check_aviary.py "$v/stock" "$v/aviary"
node scripts/verify_metalwork.mjs "$v/stock" "$v/dist" "$HOST"
diff -qr dist "$v/dist"
cmp accessories/Ultra-Aviary-1.0.0.hymod "$v/aviary/Ultra-Aviary-1.0.0.hymod"
cmp accessories/Folio-Engraving.html "$v/Folio-Engraving.html"
blender -b --factory-startup --python-exit-code 1 -P scripts/author_metalwork.py -- "$v/stock" "$v/Ultra-2.6.blend"
```

在主程序打好 Web 构建、Chromium 可用后，继续在同一 shell 执行。以下测试使用隔离浏览器数据，安装的资源来自本地候选目录。

```sh
export PREVIEW_ROOT="$HOST/dist" INK_BROWSER_EXECUTABLE=/usr/bin/chromium
aviary="$v/aviary/Ultra-Aviary-1.0.0.hymod"
(cd "$HOST" && node scripts/test-d68-ultra-upgrade.mjs "$work/25/dist" "$v/dist")
node scripts/check_aviary_app.mjs "$HOST" "$v/dist" "$aviary" "$work/ui"
node scripts/check_inscription.mjs "$HOST" "$v/dist" "$v/Folio-Engraving.html" "$aviary" "$work/samples"
python3 -B scripts/check_custom_caps.py "$work/samples"
python3 -B scripts/download_studio.py "$v/Folio-Engraving.html" "$work/samples/personal.hymod" scripts/inscription/README.txt "$work/Folio-Engraving-2.6.zip"
```

刻字样件使用浏览器本机字体生成。重制下载包时，请先检查「见字如晤」四字笔画是否完整。换字体或浏览器可能改变字形与样件哈希。

## 验收记录

- 主包提交 `107f046` 发布后，用正式地址在 Build 69 的应用构建中全新安装，并从 2.5.0 的完整缓存自动更新。HTTP 返回的清单和 24 个资源都与发布文件一致。旧版本保留，断网重开后四个新笔身可选。
- 174 个原有节点中 76 个更新，新增四组笔杆与金属件共 8 个节点。Meshopt 解码后对比 816 个缓冲区视图，几何合计 42,423,324 字节，约 40.46 MiB。贴图、解析缓存和显存另计。
- 笔尖 21 件，含肩形变化共 30 种姿态。两套笔舌有 60 组装配，243,000 个采样点的间距在 0.00300–0.01216 mm。另核对 189 处触点、7 条墨膜、3 个覆片及 531 组笔毫配合。
- 机械配合检查覆盖 49 组帽夹、49 组笔杆与握位、49 组尾插和 43 处天冠接合。四款完整装配在测试笔位中约 11.4–16.0 万三角面。实际绘制量还受选配件和机位影响。
- Khronos glTF Validator 检查解压后的 3 个主模型、20 个独立组件及 10 个刻字样件，均无错误或警告。个人笔帽覆盖七种帽型，另测混排、复杂汉字和输入限制。
- Build 67 验证 4 个新笔杆入口、21 组笔尖装配、63 个对照视角与低内存 2K 回退。Build 69 验证从 2.5.0 更新、中断保护、回退及恢复、4 套整笔、12 种原配母型与鸟形笔夹搭配、换镀层、笔位保存、停用恢复、离线重开、钢笔桌面互动和个人刻字导入。
- 测试使用桌面 Chromium 的应用构建及软件图形渲染。安卓平板的实际帧率、发热与触控体验仍需真机确认。
