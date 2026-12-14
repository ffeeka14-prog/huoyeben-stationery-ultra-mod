# 活页本+ · Ultra 2.4.0

本版保留原来的三种钢笔母型、部件名、资源挂点、材料 ID、印刷坐标和笔尖形变。共 18 个资源，33,377,309 字节（31.83 MiB）。[正式清单](https://raw.githubusercontent.com/ffeeka14-prog/huoyeben-stationery-ultra-mod/main/dist/manifest.json) 随资源一起发布。资源包只含模型、贴图和声明式配置。

## 更新与回退

在支持 Meshopt 的版本中打开「创意工坊 → 已安装 → 检查更新 → 高清文具模型 · Ultra」，确认更新。首次安装请在「发现」里打开详情。进入 0.2.2c beta（Build 67）的「发现」会自动同步目录，下载仍需确认。用默认源的设备不用填写链接。曾手动指定旧测试地址的设备，请在「下载源与目录」清空第一个输入框并保存，保留原有目录索引。自建镜像使用者请等镜像同步。

建议使用 Build 67 或兼容版本。主程序的 GLTFLoader 需要启用 EXT_meshopt_compression 解码。保留上一代缓存时可以在详情离线回退，首次安装可卸载回到内置资源。存有新材料引用的预设在旧包里会暂时缺少相应表面。

## 近看细节

- 将笔夹设为原配。经典夹在夹头用两道连续压线回转，流线夹采用宽浅槽，棱窗夹加密线材截面。另有三种笔夹、十四处金属环件、夹座过渡、笔帽、螺纹、笔杆、握位和锥头的细化。选配的珠头细夹、弧喙宽夹、双梁拱夹、嵌漆菱夹由主程序生成。
- 微距参考[写乐官网的夹头和帽环](https://sailor.co.jp/product/10-7119/)与 [LAMY 2000](https://www.lamy.com/en-st/p/lamy-2000-fountain-pen) 的金属打磨方向。按现有母款尺寸重建，不含品牌图案或官网图。窄环以轮廓为主，宽帽环另有两圈切面明暗。4K 笔尖增加沿尖身断续分布的抛光纹，保留 2.3 的折肩、墨槽、铱粒、形变及笔舌网格。
- 自动铅笔及中性笔等精修弹簧与金属套管。毛笔修整笔斗和束环，荧光笔增加握位防滑槽，修正带细化导轮、卷绕层次和回收齿。
- 「材质」关闭同步后可给笔身、笔帽和握位分别选材。新增铂银细拉丝、香槟金缎面、石墨喷砂钛、雾银微喷砂、古铜玑镂、午夜蓝玑镂、勃艮第酒红纵纹和月白贝母纵纹。朱漆波纹和烟熏胡桃木也补上专用底纹。新贴图按客户端实际的 512 × 256 采样分辨率制作。独立调整笔夹粗糙度、手部投影和光源仍由主程序负责。
- 推荐在「晨光书案」试用亮度 85%、方向 62°、补光 81%。可以用酒红纵纹搭配石墨喷砂钛帽，或月白纵纹搭配雾银帽和铂银握位。

## 制作与验证

以 2.3.0 的原始文件为建模基准。先输出未压缩的 stock，再由主程序现有的离线打包工具无损压缩出 dist。使用 Python 3、NumPy、Pillow、Node 24 和装好依赖的 Build 67 源码。碰撞测试依赖 VTK 9。下列命令从本仓库根目录执行，HOST 指向只读主程序副本。

```sh
set -eu
: "${HOST:?set HOST to the host source directory}"
work=$(mktemp -d)
mkdir "$work/22" "$work/23"
git archive 2c88cc9ca9efc76c1eaccc540d9cef469f1ee873 dist | tar -x -C "$work/22"
git archive 44d850c46cd0415fa9907872bd458bc05a3e10de dist | tar -x -C "$work/23"
export OPENBLAS_NUM_THREADS=1
python3 -B scripts/metalwork.py "$work/23/dist" "$work/build" "$HOST"
python3 -B scripts/check_metalwork.py "$work/22/dist" "$work/23/dist" "$work/build/stock"
python3 -B scripts/check_fit.py "$work/build/stock"
node scripts/verify_metalwork.mjs "$work/build/stock" "$work/build/dist" "$HOST"
diff -qr dist "$work/build/dist"
blender -b --python-exit-code 1 -P scripts/author_metalwork.py -- "$work/build/stock" "$work/Ultra-Master.blend"
```

- Blender 4.3 的独立编辑稿含 174 个部件及三组带形态键的网格。笔夹可用非破坏性细分观察。运行时几何由参数化脚本控制，编辑稿的变化须同步到生成流程。不要把工作场景直接导出覆盖正式 GLB。
- 59 个部件的几何有变化。检查 30 个笔尖状态、60 组笔舌装配、189 处铱粒配合和 531 个毛根条件。未压缩模型使用 Khronos glTF Validator 检查，压缩后按客户端解码器逐段比较 857 个缓冲视图，并核对清单大小和 SHA-256。贴图编码库版本不同可能产生不同的文件哈希。
- 解码几何共 53.98 MiB，钢笔文件压缩后 25.70 MiB。不同装配的场景开销不同，经典整笔可达约 11 万面。下载大小、几何字节和运行时内存是三种不同指标。软件渲染测量不能预测安卓真机的帧率和发热。
- 保持 schemaVersion 1 和包 ID pkg-github-ultra-stationery-3d。下一版有文件变化时必须提高版本号，重新校验，并一次发布 dist 内的资源和清单。

脚本采用 MIT 许可，生成模型和贴图采用 CC0-1.0。
