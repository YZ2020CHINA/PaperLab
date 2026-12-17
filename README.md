# PaperLab 纸感工坊

**[▶ 打开网页版，立即体验](https://yz2020china.github.io/PaperLab/)**　·　[下载插件与离线版 ZIP](https://github.com/YZ2020CHINA/PaperLab/archive/refs/heads/main.zip)　·　[完整使用说明](PaperLab/使用说明.md)

把照片变成双色孔版海报、泛黄的报纸剪贴，或边缘带纸纤维的杂志内页。打开网页版就能用示例照片试调，图片在浏览器本地处理，无需注册或上传。

[![网页版夜间模式，拖动分隔线比较左侧原图和右侧双色海报](screenshots/compare.jpg)](https://yz2020china.github.io/PaperLab/)

## 第一次试用

1. 打开网页版，点右侧 **对比**，左右拖动竖线查看「双色海报」的错版和颗粒。也可以直接拖入自己的图片。
2. 在 **组合预设** 里选 **湿墨旧报**，点 **晕染** 调节扩散量，再点 **撕纸** 改变撕口。点标签切换参数，点下方开关控制该层是否生效。
3. 滚轮放大看网点，拖动画面平移，双击复位。按 `F` 隐藏面板，按 `Esc` 返回。
4. 点 **导出 PNG** 保存原尺寸成品。分隔线和缩放只影响预览，网页版支持导出最多 3200 万像素。

![日间模式下的湿墨旧报，四周撕边、油墨晕染和纸张折痕](screenshots/newsprint.jpg)

## 选择滤镜

12 个预设共用 8 个滤镜。先从网点半调、孔版印刷、报纸印刷、影印复印和喷墨印刷中任选一种，再按 **印刷 → 晕染 → 做旧 → 撕纸** 叠加效果。每个阶段都可以单独关闭。

![PhotoCraft 输出，原图与五种印刷、撕纸和做旧的对照](PaperLab/preview.jpg)

想让黑白复印稿出现渗墨边缘，可以试试 **湿墨复印**。处理细字时，先把晕染尺寸调到 `2 px`、扩散量调到 `30`，再放大检查笔画是否粘连。

![复印局部，左侧未晕染，右侧开启油墨晕染](PaperLab/bleed-preview.png)

## 在 PhotoCraft 中使用

1. 解压 ZIP，找到包含 8 个 `.wasm` 文件的 `PaperLab` 文件夹。离线使用网页版时，直接用 Edge 或 Chrome 打开里面的 `PaperLab.html`。
2. 打开 PhotoCraft 的 **编辑 → 首选项 → 插件**，启用 **Use Additional Plug-ins Folder**，选择该文件夹后重启。已有插件目录时，把 8 个 `.wasm` 复制进去即可。
3. 打开图片，复制像素图层并隐藏原图层。从 **滤镜 → 插件** 里选择「纸感工坊」滤镜。需要透明撕边时，将背面颜色设为透明并导出 PNG。

### Windows 即时预览

需安装 Python 3.10 或更高版本（含 Tk）及支持本机控制接口的 PhotoCraft。默认从 `D:\artcraft\photocraft\PhotoCraft` 启动。如果安装在其他位置，将环境变量 `PHOTOCRAFT_CLI` 指向实际的 `photocraft-cli.exe`，并确认同目录有 `photocraft.exe`。

双击 `即时预览.pyw`，在新开的 PhotoCraft 窗口中打开原图。取消选区，选中可见的顶层像素图层，点 **开始预览**。满意后点 **保留效果**，再手动另存工程。智能滤镜保留在副本上，点 **取消预览** 可移除预览副本。

### 在网页和浮窗间传递配方

在一端点 **配方互传 → 保存配方**，另一端打开同一张原图，再选 **配方互传 → 读取配方** 导入 JSON。配方只包含参数。点 **存为预设** 可在当前环境保留配方，换浏览器前记得导出备份。

## 离线包里的示例

用 PhotoCraft 打开 `demo.PaperLab.pcraft` 或 `bleed.PaperLab.pcraft`，在图层面板切换原图和各阶段的效果。想自己调参数，可以在网页版打开 `demo.jpg`，再通过 **配方互传 → 读取配方** 加载 `demo.json` 或 `bleed.json`。

## 许可与素材

PaperLab 代码和文档采用 [MIT 许可证](LICENSE)。修改和分发时请保留版权声明与许可文本。

示例照片来自 [scikit-image astronaut](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut)，由 NASA 提供，人物为宇航员 Eileen Collins。照片为公有领域素材，人物肖像和 NASA 标识的使用请参阅 [NASA 媒体使用指南](https://www.nasa.gov/nasa-brand-center/images-and-media/)。插件使用 [PhotoCraft WASM ABI v1](https://github.com/storytold/photocraft/blob/main/docs/plugins.md)。
