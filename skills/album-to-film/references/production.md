# 从相册到成片

## 环境

在 Skill 目录外创建 Python 3.10–3.12 虚拟环境，激活后从含 `SKILL.md` 的目录运行。Windows 可用 `py` 建环境，激活后命令相同。建议每个项目只使用可信的本地媒体和新文件夹。

```sh
python -m pip install -r requirements.txt
python scripts/film.py doctor
python scripts/film.py demo ../my-demo --lang zh --size draft
```

默认使用 imageio-ffmpeg 附带的 FFmpeg。需要切换本机二进制时设置 `IMAGEIO_FFMPEG_EXE`。中文字体优先查找系统宋体、楷体或 Noto CJK，也可给渲染命令加 `--font "/path/to/typeface.ttf"` 或设置 `FILM_FONT`。字体缺失时演示会选英文，中文项目会提示补字体。仅使用有权使用的字体。HEIC/HEIF 可另装 `pillow-heif`，实际支持以本机解码器为准。

## 整理和编排

以下路径用于示意，`../album.zip` 可以换成一个目录或一张图。每个项目应在素材目录外。使用已经存在的工程时跳过 collect。

```sh
python scripts/film.py collect ../album.zip ../project
python scripts/film.py crop ../project P002 0.50 0.00 1.00 0.50
python scripts/film.py plan ../project --brief ../project/brief.json --seconds 90 --aspect 16:9 --fps 30 --mode art
python scripts/film.py board ../project
```

- `collect` 读取常用静态图像，按路径排序，修正 EXIF 朝向，生成最长边 3200 像素的 JPEG 参考、编号联系表和目录。原文件保持不变。目录中的 `similar_to` 是感知近似提示，不能替人决定取舍。`skipped` 记录部分失败条目。单张最多 64 MiB、7000 万像素，每批最多 800 张、合计 2 GiB 未压缩数据。大相册先分批。
- `crop` 的四个数为左、上、右、下边界，与完整图的宽高之比。示例取右上格。编号自动追加，分镜使用新编号。局部若需高分辨率，回到原文件检查。
- 按 `brief.json` 示例写新文件。例子里的 `art/pines.png` 是演示程序生成的前景，普通项目应删掉该字段或替换为实际前景。`plan` 会创建 `story.json`、`storyboard.md`、`prompts.json`。已有分镜时不会覆盖。直接修订 `story.json` 里的 `frames` 或其他字段，执行 `board` 刷新派生文件。清空或修改 `art_note` 后按需重新生成相应的画稿。
- `--seconds` 支持 6–900 秒。`--aspect` 支持 `16:9`、`9:16`、`1:1`。`--fps` 支持 24、25、30。所有镜头的帧数加起来正好等于总时长乘帧率后四舍五入的结果，转场包含在镜头内部。每镜至少 1 秒。

## brief 字段

`shots` 是有序镜头数组，`id` 是联系表编号，例如 `P004`。按需要从下表选填。镜头字段在 `story.json` 中继续有效，`weight` 会换算成 `frames`。

| 字段 | 含义 |
|---|---|
| `title`、`ending` | 可选开场和末尾逐字卡。不填则跳过。 |
| `style` | 在每条重绘提示词里复用的风格。 |
| `cover` | 封面镜头序号，从 1 开始，含开头卡。省略则取第一幅场景。 |
| `score`、`volume` | 本地授权配乐，如 `audio/score.wav`，增益默认 0.52。只播放一次。 |
| `key` | 单次按键采样，如 `audio/key.wav`。取开头 0.26 秒的峰值对齐字卡出现帧。 |
| `sounds` | 音效数组，如 `[{"time":8.25,"file":"audio/bell.wav","gain":0.35}]`，绝对时间为秒。 |
| `shots[].beat`、`caption` | 镜头作用与屏幕文字。空字符串代表留白。 |
| `weight` | 时长权重，正数，默认 1。两张可选字卡的权重为 0.80 和 0.91。 |
| `camera` | `locked` 静止，`push` 推近，`pull` 拉远，`pan` 平移。 |
| `focus` | 原图取景中心，如 `[0.6,0.5]`，以左上角为 0，右下角为 1。画面按填满画幅裁切，超出边界会钳制。 |
| `fx`、`at` | `still` 无特效，`light` 暖光，`steam` 热气，`water` 波光，`stars` 星光，`petals` 花瓣。`at` 是成片坐标，如 `[0.65,0.57]`。水面从 y 开始，反光以 x 为中心。星光、花瓣覆盖全屏。 |
| `enter` | `open` 上下展开，`fade` 淡化，`wipe` 斜向掠过，`cut` 直接切。首镜若选择转场，会从深蓝色纸面进入。 |
| `label`、`label_at` | 将短文字排在已留白的牌面，要求 `locked`。屏幕中心坐标默认 `[0.5,0.36]`。`label_size` 为短边比例，默认 0.052。`angle` 逆时针旋转，单位为度，范围 −45 到 45。 |
| `foreground` | 可选 `art/leaf.png`，和背景相同画幅、带透明通道的独立图层。先从底图移除同一物件。 |
| `sound`、`art_note` | 分镜音效建议和重绘说明。前者仅做记录，要混音请用 `sounds`。 |

## 出画和渲染

`art` 为默认模式，逐镜使用 `art/P001.png` 等画稿。提示词只用于协助绘图，脚本缺图会停止。相同编号复用同一画稿，若要同一照片的两个版本，可先用 `crop` 取完整画幅并得到独立编号。`print` 使用 `refs` 中图片的本地色阶、轮廓与颗粒处理，脸、文字和地标仍可能清晰可辨。两种模式都不会把文件发往外部服务。智能体调用云端绘图或音频工具时，单独遵守用户给的素材范围。

把需要的音频放在工程的 `audio/` 目录。支持 WAV、MP3、M4A、FLAC、OGG。声音不存在时移除对应字段，不要引用示例文件。未配置声音时输出无音轨视频。

```sh
python scripts/film.py render ../project --size draft --out preview
python scripts/film.py render ../project --size full --mobile --out final
```

`draft`、`hd`、`full` 短边分别为 360、720、1080 像素。`--mobile` 同时导出短边不超过 720 的轻量版。若输出目录重名，更换 `--out`，保留旧版。完整解码通过后写出成品。检查所有 `review-*.jpg`，人工复核标志、文字、私密细节、相册裁切和声音。`report.json` 的解码结果只证明文件可读且帧数正确。

## 单命令粗剪

```sh
python scripts/film.py quick ../photos ../rough --seconds 30 --size hd --aspect 9:16 --mobile
```

`quick` 自动执行 collect、plan 和 render。按原有顺序均匀选取相似度筛选后的候选，默认没有旁白、配乐或虚构字幕。也可传 `--brief` 指定脚本。用户要求完全重绘时不要用它替代 art 流程。
