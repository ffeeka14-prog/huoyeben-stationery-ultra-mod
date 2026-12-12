# 活页本+ · Ultra 2.2.0 笔尖与笔舌测试版

测试分支为 `test/ultra-2.2-profile`，开发基线为 Ultra 2.1.0 的 `0e246ee`。工作台仍用原来的三种笔身和六个资源槽。测试包与正式包共用 ID，请使用隔离的客户端数据目录。

## 模型变化

- 七组尖片覆盖圆磨、平尖和长刀。先构造未裁剪坯料的连续拱面，再按外轮廓形成笔肩、侧翼和尖根。经典宽肩还保留三个具名变形目标。焊点和铱粒顶点不变，修整金片与焊点的衔接，以及部分孔缘重叠的小面。
- 保留 FA 开肩缺口、心孔、弯月孔、音乐尖双缝三叉、帝王上置储墨片和窄肩造型。不同研磨共用同系列的笔舌。经典尖的原型和三种肩形取共同的下表面包络，避免换肩形后穿插。
- 七组各有鳍片和导轨两套笔舌，鳍片版另带墨膜。使用现有 `module=feed`、`feedOption`、`nibFamily` 联合筛选。保留原来 3 个笔舌节点名供经典尖使用，另有 18 个按系列选择的节点。音乐尖使用双导墨槽。一次只显示选中的一组。
- 保留尖片 UV、三角索引、材质、接触点、握位、帽座、笔身和笔夹，导墨结构使用新网格。包内 4K 法线与粗糙度、纵纹及其他文具资源和 2.1.0 逐字节相同。总计 72,202,614 字节，增加约 0.55 MiB。只改视觉模型，不更改书写参数。

## 对照和边界

以 [写乐长刀研](https://sailor.co.jp/product/10-7119/) 的正、侧面和 [不同研磨的侧视](https://sailor.co.jp/product/10-7121/) 校对肩线与侧翼，参考 [写乐帝王](https://sailor.co.jp/product/10-7321/)、[百乐 FA、MS、SU](https://www.pilot-custom.jp/en/feature/nib.html)、[白金 #3776](https://www.platinum-pen.co.jp/brands/3776-century/)、[Visconti Homo Sapiens](https://www.visconti.it/en/shop/1-luxury-pens/61-homo-sapiens-lava-bronze-fountain-pen.html) 和 [LAMY 2000](https://www.lamy.com/en-st/p/lamy-2000-fountain-pen)。用照片校对外形比例，按共用握位和 15.7 mm 标准露尖长度装配。内部槽道、弯月孔和交叉搭配为工作台的设计选项。没有原厂工程尺寸或扫描数据，不能据此推导实物公差和供墨性能。包内未收录官网图片。

## 复现及验证

需要 Python 3.10+ 和 NumPy。可另装 VTK 9 检查配合。命令从固定提交取出基线，只写到新建的临时目录。仓库中的历史 Blender 脚本仍适于查看原始工艺，复现本次变更请使用以下增量流程。

```sh
work=$(mktemp -d)
git archive 0e246eec72503742c1792135eb3918e4e75713fa dist | tar -x -C "$work"
python3 scripts/sculpt_nibs.py "$work/dist" "$work/candidate"
python3 scripts/check_profiles.py "$work/dist" "$work/candidate"
python3 scripts/check_profiles.py "$work/dist" dist
python3 scripts/check_fit.py dist
```

几何检查核对封闭边、绕序、法线切线、根部、形态、原有非笔舌节点、受保护数据、六个槽和八项文件哈希。配合检查覆盖 30 个尖片状态与两种笔舌的 60 个组合，以及铱粒在 0.62、1 和 1.65 倍径向缩放下的 189 个分片接触。检查结果针对导出网格。

## 安装和回退

在支持联合筛选的 Build2 中，将隔离测试源的基地址设为固定提交的 dist 目录。先检查 [清单](dist/manifest.json) 的版本和哈希，再确认更新。若客户端无法按笔尖系列筛选笔舌，请留在 2.1.0。测试完可回退已保留的前一版，或卸载恢复内置模型。请保持正式订阅和主分支不变。

脚本采用 MIT 许可，生成的模型和贴图采用 CC0-1.0。
