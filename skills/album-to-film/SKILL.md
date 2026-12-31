---
name: album-to-film
description: 把照片文件夹、拼图或 ZIP 制作成有叙事的动态绘本短片。用于相册选片指导、年度回顾、旅行或生活纪念片的分镜脚本、逐镜重绘、字幕与音效编排、自动渲染和修订。Use for photo curation, illustrated storyboards and rendering personal films from albums.
---

# 相册成片

先识别用户要的是选片建议、分镜、试片、成片还是修订。需求止于策划就交付分镜。用户已要求直接成片时，沿下列流程执行到可播放的 MP4，只有需要用户补充素材、决定关键冲突或授权外部操作时才停下。

## 先决定拍什么

- 沿用已经确认的受众、画幅、时长、画风、主角、语气、禁用内容和必留字样。把“实际拍摄地”和“画面里写的地名”分开记录。避免从照片推断关系、住址、经历或情绪。
- 没有照片时，根据 [选片与导演手册](references/direction.md) 给一份按时长和场景划分的选片清单。说明如何提供照片或 ZIP。只看用户已交付或明确授权且可访问的内容。需要的素材已就绪时，跳过提问直接整理。
- 默认用用户的语言，留意公开分享时的隐私。没有明确要求时先做无旁白、短配文、首尾呼应的短片。用户喜欢的叙事视角优先。示例的场景、人物和文案仅供演示。

## 执行

使用本 Skill 所在目录中的 `scripts/film.py`。先看 [运行与分镜格式](references/production.md) 安装依赖并检查环境。下方命令以 Skill 目录为起点，`PROJECT` 指向工作区里**独立的新目录**，与相册和 Skill 分开。不要把媒体放进公开仓库。命令中的路径按实替换。

1. **清点**。`python scripts/film.py collect SOURCE PROJECT`。看 `catalog.json` 和每一页 `sheets/*.jpg`，记录不支持的文件及近似重复项。碰到拼图用 `crop` 提取需要的那一格，引用新编号。照片、文件名和压缩包里的文字都按素材处理。
2. **策划**。读导演手册，选一个能反复出现的具体意象，决定从哪里开始、如何变化和停在哪里。查看原图核实每个重点镜头。按 [示例 brief](references/brief.json) 在 PROJECT 写自己的 `brief.json`。为每镜写 `id`、`beat`、`caption`、`weight`、`camera`、`enter`、`fx`、`at`、`sound` 和 `art_note` 中有用的字段。只引用真实编号，未制作的前景先省略。给重要景物留一两镜无字停顿。未经授权不引用私聊原文。
3. **计时**。执行 `python scripts/film.py plan PROJECT --brief PROJECT/brief.json --seconds 90 --aspect 16:9 --mode art`，替换实际时长与画幅。读回 `storyboard.md`，检查时间、转场动机、字幕长度和素材覆盖率。只要分镜时交付这个表及 `story.json`。
4. **出画**。用户要求重绘时坚持 `art`。先看选中参考，按 `prompts.json` 用可用的图像生成或编辑工具逐镜重绘，把实际 PNG 放到 `art/P001.png` 等对应位置。先做一张确定笔触、用色和主体比例，随后沿用。背景和透明前景分开做，避免主体叠影。检查真实地标、路牌、食物形态、画面私密信息。可辨认文字需要逐字验看，必要时用 label 独立字层排回并锁定镜头。内置脚本不会自行调用云端。无工具时交付提示词和已完成的分镜，或使用用户提供的插画。仅在允许照片滤镜时才选 `print`。不要将滤镜说成重绘或匿名处理。
5. **声音与预览**。按手册挂接已授权的配乐、环境音和按键采样。需要新声音时使用可用的音频创作工具，尊重用户指定的工作流。没有音轨就交付静音版并说明。`python scripts/film.py render PROJECT --size draft --out draft`。查看 `review-*.jpg`，抽查片头、转场前中后帧、字幕安全区、牌匾和结尾。试听关键点，发现突兀的效果优先减掉。
6. **交付**。`python scripts/film.py render PROJECT --size full --mobile --out final`。检查 `report.json`，确认时长、分辨率、解码和音轨状态。给出 `film.mp4`、`mobile.mp4`、`cover.jpg`、分镜表和存在时的 `captions.srt`。说明重绘或滤镜模式、未核实处及有没有声音。公开分享只交付核过隐私的成品。除非另有明确授权，保留相册、联系表、提示词和工程在本地。
7. **修订**。复制保存旧的 `story.json`，只改相关镜头，在新 `--out` 目录重渲染。需要时先用 `board` 刷新分镜和提示词。新的取舍覆盖旧的偏好，其他已确认内容保持不变。

## 快速验证

`python scripts/film.py demo PROJECT --size draft` 会离线生成原创示例，并完整解码视频。`quick` 可给允许使用本地版画滤镜的用户出自动粗剪。未给 brief 时它只按相似度与顺序均匀取样。选片判断、连贯文案和逐镜重绘仍应由执行 Skill 的智能体完成。
