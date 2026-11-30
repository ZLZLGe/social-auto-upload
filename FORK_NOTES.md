# social-auto-upload（ZLZLGe fork）

本仓库 fork 自 [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload)，遵循上游 MIT 协议，版权归原作者。

## 这个 fork 的改动

- 抖音视频上传上下文启用 `bypass_csp=True`。抖音上传页的 CSP 不允许 `blob:` Worker，而上传组件用 Worker 做分片，不开这个选项会一直「上传失败」。
- 记录 `create_v2` 发布接口的响应体，并在上传失败时保存进度区文字和截图，方便定位发布错误。
- 视频上传连续失败 2 次就放弃，不再无限重试。
- 发布成功后等待跳转的时间从 3 秒放宽到 15 秒，避免误判后重复点击发布。
- 标题输入兼容抖音的「填写作品标题 / 添加作品标题」两种 placeholder。
- 转载声明支持选择「取材站外」。
- 定时发布改为在时间列精确点选时分并回读校验，避免日期组件把时间重置成最早可选值。
- 抖音图文发布移除会令创作者页面渲染空白的 `set_init_script`，并为「发布图文」标签与上传输入框增加显式等待。
- 新增抖音长文章发布能力（`DouYinArticle` / `sau douyin upload-article`）：支持 Markdown/TXT/JSON 正文与文内插图、文章头图与封面（自动等待裁切弹窗 loading 结束并确认）、话题弹窗搜索选择（最多 5 个）、配乐搜索选择、定时发布、`--prepare-only` 预演及可选代理（`--proxy` / `DOUYIN_PROXY`）。
- 小红书只在显式提供来源时才勾选「来源转载」，避免空来源被默认打成转载。

## 注意

- `cookies/`、`conf.py`、`content/`、`qrcode.png`、`tools/` 属于本地账号、内容和调试产物，已在 `.gitignore` 中排除，不要提交。
- 如果用 `vstack` 等方式给视频补边，记得加 `setsar=1`。否则 SAR 可能被写成异常值，抖音发布接口会报 `532：请上传长宽比例不超过1:10的作品`。

## 使用

安装、CLI 和 Skill 用法见上游 README；`conf.example.py` 复制为 `conf.py` 后按需修改。