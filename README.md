# Album to Film · 相册成片

把散落在相册里的照片，剪成有开头、有转折、有回声的动态绘本。这个 Codex Skill 会指导选片、整理拼图、编写镜头和字幕，再用随附的 Python 渲染器导出 MP4。

**[下载可安装的 Skill ZIP](https://github.com/jerryclt2005-star/album-to-film/releases/latest/download/album-to-film.zip)**　·　[下载 16 秒示例影片](https://github.com/jerryclt2005-star/album-to-film/releases/latest/download/demo.mp4)　·　[看选片指南](skills/album-to-film/references/direction.md)

![原创示例中，落日、街灯与杯中热茶接续出现](docs/filmstrip.jpg)

示例《天黑以后，太阳去哪儿了？》的插图由随包代码原创绘制。它是无声的，下载后可以离线重新生成。

## 怎么用

**让 Codex 安装**　把下面这句发给支持 Skills 的 Codex，安装完成后重启 Codex。

> 请安装 https://github.com/jerryclt2005-star/album-to-film/tree/main/skills/album-to-film 的 Skill，在独立 Python 环境里按 requirements.txt 安装依赖，运行 doctor 后帮我做一次离线 demo。

**手动安装**　下载上面的 Skill ZIP。解压后将含 `SKILL.md` 的整个 `album-to-film` 文件夹放到 `~/.codex/skills/`，自定义了 `CODEX_HOME` 则使用其下的 `skills/`。Windows 可放到 `%USERPROFILE%\.codex\skills\`。最终路径应形如 `~/.codex/skills/album-to-film/SKILL.md`。GitHub 的绿色 Code 按钮下载的是完整仓库，安装时只取其中的 `skills/album-to-film/`。

**发出第一条请求**　可以从选照片开始，也能一次做完。

> $album-to-film 我想做一部 90 秒旅行短片，准备发朋友圈。请先给我选片建议，等我上传 ZIP 再出分镜。

> $album-to-film 用我提供的 ZIP 直接做一支两分钟的横屏年度回顾。不要人物特写，模糊日期，食物多留几秒。把照片重绘成水彩，字幕短一点，不加旁白。先低清自检，再给我高清和手机版。

## 在本机试跑

推荐 Python 3.10–3.12。先进入含 `SKILL.md` 的文件夹。下面以 macOS 或 Linux 为例，示例输出在新建的 `~/film-demo` 中。

```sh
python3 -m venv "$HOME/.venvs/album-to-film"
source "$HOME/.venvs/album-to-film/bin/activate"
python -m pip install -r requirements.txt
python scripts/film.py doctor
python scripts/film.py demo "$HOME/film-demo" --size hd --mobile
```

Windows PowerShell 可以直接使用虚拟环境的解释器。

```powershell
py -m venv "$HOME\.venvs\album-to-film"
$python = "$HOME\.venvs\album-to-film\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python scripts/film.py doctor
& $python scripts/film.py demo "$HOME\film-demo" --size hd --mobile
```

想试自己的照片，可运行下方命令。`photos` 是照片目录，也可换成 ZIP 路径。第二个路径应指向尚不存在的独立目录。

```sh
python scripts/film.py quick ../photos ../first-cut --seconds 45 --aspect 9:16 --mobile
```

| 路径 | 可以得到什么 | 使用条件 |
|---|---|---|
| `demo` | 16 秒原创短片，可复现分镜、透明前景、文字和水面效果 | 装好依赖即可 |
| `quick` | 按相似度和顺序选片，本地版画滤镜粗剪 | 无需 API 密钥。默认留白，使用 `--brief` 可加字幕和动作 |
| `$album-to-film` | 智能体看图选片、写故事、规划重绘、组织声音与自动出片 | 真正重绘需可用的绘图工具或自备插画。新配乐和音效需相应工具或授权音频 |

`art` 模式缺画稿时会停下并报告缺失文件，避免把原图误放进成片。`print` 的滤镜仍会保留可识别的脸和文字。脚本本地运行，默认不联网传图。若智能体使用云端绘图，请先确认素材可以交给该服务。不要将工作相册、联系表或带有私人信息的分镜上传到公开仓库。

## 编辑和交付

- 首选 `story.json` 修订时间、用字、动作和取景中心。`storyboard.md` 可直接审阅。重渲染时换一个 `--out` 名称即可保留旧版。
- 默认支持 16:9、9:16 和 1:1。可导出 1080p、720p、字幕 SRT、无字幕场景封面及逐镜预览。移动版沿用原音轨。
- 音频可在分镜里指定配乐、按键采样、定时音效。未提供音频时输出无声视频。渲染后自动完整解码，校验总帧数并写入 `report.json`。
- [执行说明](skills/album-to-film/SKILL.md) · [分镜格式与命令](skills/album-to-film/references/production.md) · [示例 brief](skills/album-to-film/references/brief.json)

在仓库根目录运行 `python -m unittest discover -s tests -v` 可检查 ZIP 读入、拼图裁切、隐私元数据、时间轴、音画同步和导出。
