# GitHub 发布与协议注意事项

> 给第一次发开源项目的你：协议怎么选、什么不能传、仓库怎么设、出了事怎么办。

---

## 1. 先给结论（针对这个项目）

| 事项 | 建议 |
|---|---|
| 代码协议 | **MIT**（你已选） |
| 文档 / 示例数据 | MIT |
| 角色形象（吐司蟹） | 你选了 MIT —— 意味着**别人可以商用**；如果不想，改成 CC BY-NC 4.0 并单独放 `assets/character/LICENSE` |
| 音乐 / 歌词 / 成片 | **不进仓库**，只在 README 放视频平台链接 |
| 模型 / 帧序列 / 大文件 | 不进 Git，放本地或 Releases |
| 首发方式 | 公开仓库 + v0.1.0 Release，明确写「alpha，仅支持纸艺风」 |

---

## 2. 常见协议对比

| 协议 | 能商用 | 能闭源改 | 必须开源衍生 | 专利授权 | 适合 |
|---|---|---|---|---|---|
| **MIT** | ✅ | ✅ | ❌ | 未明确 | 工具、库、想被广泛使用 |
| Apache-2.0 | ✅ | ✅ | ❌ | ✅ 明确 | 企业友好、稍正式 |
| GPL-3.0 | ✅ | ✅ | ✅ 必须 GPL | ✅ | 想强制回馈社区 |
| AGPL-3.0 | ✅ | ✅ | ✅ 含网络服务 | ✅ | SaaS 也要开源 |
| CC BY 4.0 | ✅ | ✅ | ❌ | — | 文档、图片、素材 |
| CC BY-NC 4.0 | ❌ | ✅ | ❌ | — | 角色/美术，**不是软件协议** |
| CC0 | ✅ | ✅ | ❌ | — | 放弃版权，公共领域 |

**关键点：**

- **CC 协议不适合代码**。OSI 不认可 CC 系列为开源软件协议；代码用 MIT/Apache/GPL。
- **MIT 不要求衍生作品开源**。别人可以拿你的代码闭源卖钱，只要保留版权声明。
- **MIT 没有明确专利授权**。如果担心专利问题，用 Apache-2.0。
- **GPL 有传染性**。别人基于你的代码发布，必须也开源；很多公司会避开。

---

## 3. MIT 到底要求你做什么

你只需要：

1. 仓库根目录放 `LICENSE`，写清楚版权人 + 年份 + MIT 全文（已放）。
2. 别人复制、修改、再发布时，保留你的版权声明和许可声明。
3. 不提供任何担保（免责）。

你**不需要**：

- 提供技术支持；
- 接受别人的修改；
- 对别人用你的代码造成的损失负责。

你**不能**：

- 用 MIT 去授权不属于你的东西（比如歌曲、字体、第三方库）。

---

## 4. 「全部 MIT」的真实后果

你选了代码 + 文档 + 角色形象全部 MIT。这意味着：

- ✅ 传播最快，别人敢用；
- ✅ 别人可以拿吐司蟹做头像、做周边、甚至商用；
- ❌ 你无法阻止别人用你的角色赚钱；
- ❌ 你很难再改成「仅限非商用」（已经授出的权利收不回）。

**如果你在意角色 IP**，两个补救方案：

1. 现在改：根目录 `LICENSE` 保持 MIT（代码），新增 `assets/character/LICENSE` 用 **CC BY-NC 4.0**，并在 README 写清楚「代码 MIT，角色形象 CC BY-NC」。
2. 保持 MIT，但把「吐司蟹」注册为商标（成本较高，个人项目一般不做）。

> 我的建议：**代码 MIT + 角色 CC BY-NC**。既不妨碍别人用工具，又保护角色。你之前选的是全部 MIT，要不要调整由你定。

---

## 5. 第三方依赖的协议（很容易踩坑）

你调用的库，协议不归你管，但**分发**时要合规：

| 依赖 | 协议 | 注意 |
|---|---|---|
| librosa | ISC | 宽松，保留声明即可 |
| numpy / scipy / soundfile | BSD-3 | 宽松 |
| faster-whisper / CTranslate2 | MIT | 宽松 |
| OpenAI Whisper 模型 | MIT（以官方 model card 为准） | 不要提交模型文件 |
| websocket-client | Apache-2.0（以 PyPI 为准） | 保留 NOTICE |
| Pillow | HPND | 宽松 |
| ffmpeg | LGPL-2.1+ / GPL（取决于编译选项） | **不要随手把 ffmpeg.exe 打进 Release**；让用户自己装最省事 |
| p5.js（如果以后加像素/蜡笔风） | LGPL-2.1 | 打包 `p5.min.js` 要附协议、提供源码、允许替换；用 CDN 最省事 |
| p5.brush | 以仓库 LICENSE 为准 | 用前先看 |
| Chrome / Edge |  proprietary | 只调用，不分发 |
| Microsoft YaHei |  proprietary | **不要提交字体文件**；用系统字体名即可 |

**做法：**

- 新建 `CREDITS.md`，列出每个第三方库、协议、链接。
- 不要复制别人的 `p5.min.js` 进仓库，除非你愿意处理 LGPL 合规。
- 不要把 ffmpeg 二进制放进 Git；需要打包时单独看 LGPL/GPL 要求。

---

## 6. 绝对不能提交的东西

| 类型 | 例子 | 原因 |
|---|---|---|
| 歌曲 | `song.mp3`、`*.wav` | 版权；DMCA |
| 成片 | `mv.mp4`、`*.webm` | 版权 + 体积 |
| 完整歌词 | `lyrics.srt` 真实歌词 | 版权 |
| 模型 | `models/`（1 GB） | 体积；GitHub 单文件 100 MB 限制 |
| 帧序列 | `frames/`（几千张） | 体积 |
| 密钥 | API Key、token、cookie | 安全 |
| 个人信息 | 手机号、身份证、住址 | 隐私 |
| 登录态 | `cookies.txt`、`login_headers.txt` | 账号安全 |
| 来源不明的素材 | 网图、字体、音效 | 版权 |

`.gitignore` 已经覆盖大部分。**每次 `git add` 前先 `git status` 看一眼。**

---

## 7. 首次发布步骤

### 7.1 先在 GitHub 建空仓库

- 仓库名：`toast-crab-mv`
- **不要**勾选「Add README / .gitignore / license」（本地已有，避免冲突）
- 可见性：Public（想先私有也行，准备好再公开）

### 7.2 本地初始化并推送

```bash
cd D:\桌面\toast-crab-mv

git init
git config user.name "你的名字"
git config user.email "你的GitHubID@users.noreply.github.com"   # 用 noreply，避免暴露真实邮箱

git add .
git status                 # 确认没有 mp3/mp4/models/config/config.json
git commit -m "feat: ToastCrab MV v0.1 - paper-collage MV generator"

git branch -M main
git remote add origin https://github.com/<你的用户名>/toast-crab-mv.git
git push -u origin main
```

> 用 GitHub 网页 / `gh repo create` 都可以。首次 push 需要登录（PAT 或 SSH）。

### 7.3 发布第一个 Release

- Tag：`v0.1.0`
- 附件：源码 zip（GitHub 自动生成即可），**不要**附歌曲/成片
- 说明写清楚：
  - 当前支持：Windows、纸艺风、吐司蟹、SRT 歌词
  - 不支持：竖屏、自定义角色、AI 编故事（放到 Roadmap）
  - 安装步骤、已知问题

---

## 8. 仓库设置清单

- [ ] 仓库描述（一句话）+ Topics：`music-video` `canvas` `python` `ffmpeg` `whisper` `lyrics` `mv`
- [ ] Social preview 图（1280×640）
- [ ] README 顶部放 1 张截图 / GIF（< 5 MB）
- [ ] 开启 Issues
- [ ] （可选）开启 Discussions
- [ ] （可选）`CONTRIBUTING.md`：说明 PR 规范、贡献默认按 MIT 授权
- [ ] （可选）`CODE_OF_CONDUCT.md`
- [ ] （可选）`SECURITY.md`：漏洞怎么私密报告
- [ ] （可选）Dependabot / Secret scanning
- [ ] （可选）GitHub Pages 放文档或在线预览

---

## 9. 隐私与安全

1. **邮箱**：用 GitHub 的 `noreply` 邮箱提交，避免真实邮箱进入公开 commit。
2. **个人信息**：README、示例、截图里不要出现手机号、学校、住址。
3. **密钥**：永远不要提交 `.env`、API Key、cookie。
4. **一旦泄露**：视为已泄露，立即**作废/轮换**，再考虑用 `git filter-repo` 清理历史。清理历史不等于别人没保存。
5. **GitHub Actions**：
   - 不要用 `pull_request_target` 直接 checkout 并执行不可信 PR 的代码（会被偷 secret）。
   - 第三方 Action 尽量固定到 commit SHA。
6. **不要接受**：混淆过的代码、二进制 blob、来源不明的「加速脚本」。

---

## 10. 版权与 DMCA

- 仓库不放歌曲、成片、完整歌词。
- README 写免责声明：仅供个人学习；音乐版权归原作者。
- 演示视频放 B 站 / YouTube，不放仓库；平台有 Content ID，被识别是平台层面的事，不影响代码仓库。
- 如果收到 DMCA / 侵权通知：**先下架相关内容**，再沟通；不要硬扛。
- 用户上传自己的歌到本地工具，版权责任在用户；README 要写清楚。

---

## 11. 维护与协作

- **Issue 模板**：Bug / Feature / Question 三类，降低沟通成本。
- **PR**：要求说明「改了什么、为什么、怎么测」；CI 跑 `python -m py_compile` 和配置 JSON 校验。
- **版本号**：`v0.4.0` → `v0.5.0`（加功能）→ `v0.5.1`（修 bug）。
- **CHANGELOG.md**：每个版本记 3–5 条，用户爱看。
- **不要承诺时间**：Roadmap 写「计划」，不写「保证」。

---

## 12. 第一次发项目最容易踩的 10 个坑

1. 把 `song.mp3` / `mv.mp4` 提交了 → 仓库巨大 + 版权风险。
2. 把 `config/config.json`（含本机路径/个人信息）提交了。
3. 用了 CC BY-NC 授权代码 → 别人不敢用，也不算标准开源。
4. 以为 MIT 能阻止别人商用 → 不能。
5. 把 ffmpeg.exe / 字体文件打进 Release → 协议合规问题。
6. 用真实邮箱提交 → 公开可查。
7. README 没有截图 / 演示 → 没人知道能做什么。
8. 一上来就写「支持所有平台 / 所有风格」→ 期望管理失败。
9. 没有 `.gitignore`，后来想删大文件 → 历史里还在，仓库永远很大。
10. 把「爬虫 / 绕过限制」的代码放进主仓库 → 平台投诉 / 法律风险。

---

## 13. 你现在的仓库状态

- [x] `LICENSE`（MIT）
- [x] `.gitignore`（音频/视频/模型/帧/本地配置）
- [x] `README.md`（定位、快速开始、版权声明）
- [x] `docs/00`–`06`
- [x] 无歌曲、无成片、无真实歌词、无个人信息
- [ ] `CREDITS.md`（第三方依赖清单）—— 建议补
- [ ] 截图 / GIF —— 建议补
- [ ] GitHub 仓库创建 + 首次 push —— 需要你操作
- [ ] v0.1.0 Release —— 需要你操作

---

## 14. 一句话总结

**代码 MIT 没问题；真正要守的是三条：不传歌、不传片、不传密钥。**  
协议只保护「你写的东西」，保护不了「你用的别人的东西」——所以第三方素材和音乐，永远单独确认授权。
