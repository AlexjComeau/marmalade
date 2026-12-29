<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade：查明 AI 向你的买家推荐了哪些品牌。">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;简体中文&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center"><sub>这是一份译文。内容以<a href="README.md">英文 README</a> 为准。</sub></p>

<p align="center">由 <a href="https://github.com/AlexjComeau">Alex Comeau</a> 开发</p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="测试"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="MIT 许可证"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 或更高版本">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="无依赖">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="回答由 Jev 1.14 打分"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Glama 上的 Marmalade"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/demo/">演示报告</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://alexjcomeau.github.io/marmalade/guides/">指南</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">文档</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">对比</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">更新日志</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">讨论区</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## 别再为 AEO / GEO 花几百美元了。

**Marmalade 是一款免费开源的 AI 可见度追踪工具：它把买家会问的问题抛给 ChatGPT、Gemini、Perplexity 和另外四个 AI 引擎，让你看到它们推荐了哪些品牌，并按优先级列出要写或要修什么，好让它们也提到你。**

**交给你的智能体。** 把这一行粘贴到 Claude Code、Codex、Cursor 或任何编程智能体里：

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

大约 15 分钟后，花费 $0，你的智能体就会交给你这些东西：

| | |
| - | - |
| **AI 就绪得分和修复办法** | 用最多 19 项检查看 AI 机器人能不能访问、读懂你的网站，给出一个满分 100 的得分和它在初创公司网站中的位置，为它能写的每一处修复起草内容，并附一份最后合成一个拉取请求的清单 |
| **公司识别检查** | AI 引擎能否从首页看出你是哪家公司、哪些网站和你重名，以及可以直接粘贴的 JSON-LD |
| **llms.txt 草稿** | 智能体最先读取的关键页面索引，根据你的站点地图起草 |
| **Markdown 副本** | 每个页面的 Markdown 版本，这是 AI 机器人最容易读的文本 |
| **初步扫描** | 通过你已有的编程智能体问 10 个买家会问的问题，再给你一份报告，写明谁被提到了 |
| **计划** | 先写什么、先修什么，按每项行动涉及的回答数量排序 |

不需要账户、银行卡和密钥。初步扫描需要你的机器上有已登录的 Claude Code、Codex 或 Gemini CLI。它用的是你在该智能体上的套餐额度，所以智能体会先征得你的同意。这些回答来自智能体自己的模型，可能和 ChatGPT 应用里显示的不一样，报告里也会如实标注。如果网站在 JavaScript 运行之前不显示任何文字，会先修复这一点，之后再做 Markdown 副本。想要各个应用自己的回答，再添加一个密钥即可。[AGENTS.md](AGENTS.md) 是智能体逐步照着执行的操作手册。

你经营一家提供 AI 搜索服务的代理机构？改贴下面这一行，智能体会搭好 [Agency Mode](#agency-mode)，并录入你的第一批客户：

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

在 Claude Code 里从头到尾完成设置（1:37）：

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

在 AEO（答案引擎优化）方面，它是 Profound、Peec AI 和 Jam 的开源替代品。它在你自己的机器上运行，保存每一条回答。要追踪买家使用的应用，你只需为 API 调用付费：每周在六个引擎上各问 50 个问题，每月约 **$4.80**。Jam 的入门套餐为同样的追踪标价每月 $144（[所有套餐对比](docs/compare.md)）。

<p align="center">
  <img src="docs/demo.gif" width="800" alt="一条命令生成示例项目，然后打开报告：得分、趋势线和排行榜">
</p>

安装之前先看看效果：[演示报告](https://alexjcomeau.github.io/marmalade/demo/)，或者[PostHog 的一份真实报告](https://alexjcomeau.github.io/marmalade/posthog/)（[它的文件](examples/live-report/)），它来自五个引擎的 118 条回答，花费 20 美分。还有几张卡片，展示了在产品分析、CRM 和邮件营销方面[AI 提到了谁](examples/who-gets-named/)。

## 开始使用

想自己动手运行，就在终端里安装：

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

没用过 pipx？[先安装它](https://pipx.pypa.io)。如果用 uv：`uv tool install marmalade-ai`。之后用 `pipx upgrade marmalade-ai` 升级，用 `pipx uninstall marmalade-ai` 卸载。Windows 的说明见 [FAQ](docs/faq.md)。不用终端？[这个模板](https://github.com/AlexjComeau/marmalade-template)在 GitHub 的服务器上每周运行 Marmalade，全程在浏览器里设置；[代理机构模板](https://github.com/AlexjComeau/marmalade-agency-template)为每个客户做同样的事。

bash、zsh 和 fish 的 Tab 补全：[docs/completion.md](docs/completion.md)。`marmalade docs` 会打印随你所装版本一起发布的指南，供你或你的智能体阅读：[docs/docs-command.md](docs/docs-command.md)。

1. **免费给你的网站打分。** `marmalade audit yoursite.com` 会用最多 19 项检查看 AI 机器人能否读取你的网站，给出一个满分 100 的得分，并告诉你一组初创公司网站中有多大比例得分更低（[是哪些网站](docs/benchmark.md)）。加上 `--kit fixes`，它会把能做的每一处修复都起草好，写进一个文件夹，并附一份最后合成一个拉取请求的清单。加上 `--all` 可以读取 sitemap 中最多 500 个页面（用 `--pages` 可提高到 5,000），并指出 AI 机器人读不了或用不了的页面；`--vs rival.com` 把你的网站和最多另外四个网站逐项并排比较；`--html` 把检查结果写成一个可以转交给别人的页面（[检查说明](docs/audit.md)）。无需密钥，无需项目。`marmalade gate` 在每个拉取请求上运行同样的检查，哪个请求让情况变差，就判它不通过（[门禁说明](docs/gate.md)）。
2. **选择 Marmalade 怎么提问。** 没有 Marmalade 账户，三种方式可以在同一个项目里混用。

   | | 回答来自 | 费用 |
   | - | - | - |
   | **你的编程智能体**：Claude Code、Codex 或 Gemini CLI | 智能体自己的模型，依据它所掌握的知识 | 除你的套餐外没有其他费用，无需密钥 |
   | **你自己的路由密钥**：OpenRouter 或你自己的 | 通过 API 调用任意模型 | 按你的路由服务的价格 |
   | **一个 [Treg](https://treg.to) 密钥** | 买家使用的应用：ChatGPT、Gemini、Perplexity、Google AI Mode 和 AI Overviews、Copilot、Claude | 按回答计费，多数不到一美分 |

   编程智能体的回答不是 ChatGPT 应用的回答，所以报告把它们分开列出。只有 Treg 密钥能问到应用本身（[每种方式测的是什么](docs/own-key.md)）。你也可以自己去问，完全免费：`marmalade paste` 把本周的问题写进一个文件，你在 ChatGPT、Gemini 或 Google 里逐个提问，再把回答粘贴回去，`marmalade paste --import FILE` 会像扫描结果一样存下它们。
3. **设置并做一次初步扫描。** `marmalade start yoursite.com` 会先看看你手头有哪些可用的方式。已登录 Claude Code、Codex 或 Gemini CLI 但没有密钥时，它会提议使用该智能体（也可以用 `--engine claude_code`、`codex` 或 `gemini_cli` 直接指定）；有 Treg 密钥时，它会要求你输入密钥，输入内容不会显示，并把密钥保存在项目的 `.env` 文件中。你确认后，它会根据你的首页起草竞争对手和约 25 个问题。然后它会提供一次初步扫描：用你的智能体问 10 个问题，或者有密钥时在 ChatGPT、Google AI Overviews 和 Perplexity 上问 10 个问题，约 5 美分。每个花钱的步骤之前它都会先询问你，最后会打开你的报告。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="没有 Treg 密钥、机器上有 Claude Code 时运行 marmalade start：它提议使用 Claude Code，用它起草 5 个竞争对手和 25 个问题，在你自己的套餐上问 10 个问题，不产生 Treg 费用，并写出你的报告。Codex 和 Gemini CLI 的做法相同。">
  </picture>
</p>

4. **检查草稿，然后扫描全部。** `start` 会创建一个项目文件夹 `marmalade-yoursite-com`。阅读其中的 `marmalade.toml`，这个文件列出你的品牌、竞争对手和问题。改掉它判断错的竞争对手，删掉没有买家会问的问题。然后：

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` 会先打印价格，并在 marmalade.toml 的 `max_cost` 处停下。`marmalade schedule` 让它定时运行，支持一行 cron、一个 macOS launchd 任务、一个 Windows 计划任务，或者一个 [GitHub Actions 工作流](examples/scheduled-scan/marmalade.yml)，后者在你的电脑关机时也能运行。在 `.env` 中加入 Slack、Discord 或 Teams 的 webhook，每次运行都会把核心数字发到那里（[两分钟设置](docs/slack.md)）。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="五个步骤及其命令：设置（init、doctor）、扫描（scan）、阅读（report、changes）、修复（plan、why、verify）、重复（run、schedule、slack）。">
  </picture>
</p>

还没有密钥？`marmalade demo --open` 会生成一个虚构项目并打开它的报告。在项目中直接运行 `marmalade`，它会告诉你当前进展和下一步该运行什么。[上手十分钟](docs/quickstart.md)为软件公司、本地商家、代理机构和开源项目各准备了一条简短路径。产品自己的用词，例如初步扫描、计划和简报，都在[术语表](docs/glossary.md)中有定义。

## 工作原理

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="你的问题有三种提问方式：你已有的编程智能体，无需密钥；Treg 密钥，用于买家使用的应用，例如 ChatGPT、Gemini 和 Google；或你自己的路由密钥，通过 API 调用任意模型。每条回答都存储在你的机器上。根据这些回答，你会得到报告、计划和一个供你的智能体使用的 MCP 服务器。">
  </picture>
</p>

Marmalade 按你选择的方式提出每个问题，并把完整回答存储在你的机器上。从得分到计划，其余一切都由这些已存的回答得出，报告会说明每条回答是怎么问的：应用（App）、API 或编程智能体（Coding agent）。

使用 Treg 或 OpenRouter 密钥时，每条回答由 [Jev](docs/judging.md) 打分一次，每条约 $0.0001。Jev 是 TypeSafe 的决策模型。它判断回答真正指的是哪些品牌，以免常用词或与你同名的其他公司被算到你头上。它还会判断回答如何描述每个品牌、推荐了哪一个，以及有没有说错你的事实。Jev 只返回标签和概率，从不自己生成文字，模型版本会和打分结果一起存储（[Jev 被问了什么，逐字列出](docs/judging.md)）。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start 用一次调用（不到一美分）读取你的网站，起草 5 个主题，每个主题 5 种问法。展开一个主题 agency crm：点出你所在细分领域的问法、一个具体场景、“best”式问法、聊天式问法和一个“怎么做”式问法。没有任何问题提到你或竞争对手。">
  </picture>
</p>

## 你能得到什么

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="基于演示数据的 marmalade 报告：一句话摘要、前三项行动、可见度、引用率、平均位置、趋势线和排行榜">
  </picture>
</p>

### 三个数字

| 指标 | 含义 |
| - | - |
| 可见度 | 提到你的回答所占的比例 |
| 引用率 | 链接到你网站的回答所占的比例 |
| 平均位置 | 在你被提到时，你在所追踪品牌中的位置 |

可见度 40% 的意思是，每 100 条计入的回答中有 40 条提到了你。每次扫描的回答都会有差异，所以每个数字都带有一个噪声区间，小于该区间的变动会被标为“在噪声范围内”。提到了你或某个竞争对手的问题仍会被提问，但不计入得分，所以数字只来自任何品牌都有可能被提到的问题。每个数字都由这样的回答得出（[详细算法](docs/scoring.md)）：

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="一条虚构的 AI 回答，针对“小型代理公司最好的 CRM”，提到了三个品牌，Lumen 排第二，引用了 Lumen 自己网站上的一个链接，并对语气打了分，以及它如何计入可见度、引用率和平均位置。">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="在 118 条回答上可见度为 43%，噪声区间为正负 9 个百分点，即 34% 到 52%。与下一次扫描相比，47% 在噪声范围内，58% 是真实变化。回答越多，噪声区间越窄：25 条时正负 19，118 条时正负 9，300 条时正负 6。">
  </picture>
</p>

### 谁被提到，以及怎么被提到

- **排行榜。** 与你选定的竞争对手对比，附带每个品牌的声量份额、趋势线，以及按引擎、主题、问题、买家阶段、提问者和受众的细分。
- **从第一份报告起就有竞争对手地图。** 它显示每个主题下回答提到了谁，包括你还没追踪的名称。`marmalade discover` 会列出这些名称，`marmalade add-competitor` 可以把其中一个加入追踪，做法是重新读取已有的回答，不用再提任何问题。
- **AI 如何描述你。** 各引擎最新写下的关于你的那句话并排显示，附有每次提及的语气。提到你的回答会对照你的 `facts.md` 检查，错误的价格、错误的套餐，或者对另一个产品的描述都会被标出。
- **你的细分领域与其余部分。** 设置 `niche`，或者让 Marmalade 从你的问题中识别，报告就会把你的数字拆成提到该领域的问题和其余问题两部分。
- **AI 回答安装了什么。** 如果你发布软件包，`marmalade picks` 会列出已存回答中安装或导入的软件包，编程智能体排在最前。把你自己的包写进 marmalade.toml 的 `packages`，它还会显示没选中你时选了什么（[用法](docs/picks.md)）。免费。
- **回答本身。** 在报告中打开任一问题，就能读到每个引擎说了什么，所有被追踪的品牌都有标记，还有它引用的页面，按类型分组：你的网站、竞争对手的网站、评测网站、社区和文档。

### 要修什么

`marmalade analyse` 把回答变成计划：按优先级排序的行动，共五类。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="回答可能显示的五种情况各对应一类行动（写一个页面、修一个页面、网站设置、获得收录、加入讨论串）。计划按涉及回答的比例排序，AI 机器人被拒之门外的问题排在最前。">
  </picture>
</p>

每项行动都会说明背后有多少条回答，并附带可以交给你自己的智能体的说明。`marmalade next` 会告诉你现在值得做什么。`marmalade brief ID` 会根据回答和引擎引用的页面写出一份页面简报：谁取代你被提到、那些页面有哪些你的页面缺少的内容、一份大纲，以及你可以使用的事实。你的智能体或撰稿人来起草页面，或者由 `marmalade draft ID` 根据简报和你的事实写出第一稿，通过 Treg 或你机器上的编程智能体。如果某项行动是请某个网站收录你，或更正它对你的说法，`marmalade draft ID` 写的则是要发出去的邮件：免费，而且不会发送任何内容。草稿检查 `marmalade check draft.md --for ID` 会把任何草稿与简报对照，并列出任何不在你的事实文件中的数字。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="循环：扫描，用 marmalade next 决定，拿到简报，你的智能体写页面，检查草稿，在下一次扫描时验证。">
  </picture>
</p>

`marmalade why ID` 会读取引擎为某个问题引用的页面，列出它们与你的页面有何不同，例如对比表格、FAQ、价格、日期或结构化数据。它显示的是那些页面有什么，不能说明引擎为什么选了它们。页面上线后，用 `marmalade action ID --status shipped --url https://...` 标记它，继续扫描，`marmalade verify` 会告诉你回答是否发生了变化，或者新页面是否被引用了。完整流程，一步一步来：[docs/next-steps.md](docs/next-steps.md)。

### 警报、数据和其他功能

- **警报。** 一个问题在三个引擎上丢失、回答里的事实有误或某个引擎宕机，这些内容会排在报告、摘要以及 Slack、Discord 或 Teams 消息的最前面。`marmalade changes` 会打印自上次扫描以来的变化。
- **已存回答里还能读出什么。** 报告还会显示各品牌的正面提及如何随时间变化、你差一点拿下的问题（引用了你的网站却没提到你，或某个竞争对手只比你多被提到一点）、每个引擎的回答来自哪几类网站、引擎依赖哪些第三方页面以及这些页面把谁和你放在一起提，还有自上次扫描以来被引用变少的你的页面和首次被引用的竞争对手页面。全部来自你已有的回答，不用再问一次。
- **llms.txt 草稿。** `marmalade llms-txt yoursite.com` 根据你的站点地图和每个页面的标题与描述，写出 AI 智能体最先阅读的关键页面索引。免费，无需项目，是一份发布前需要通读的草稿。
- **引擎眼中的你。** `marmalade identity yoursite.com` 检查首页有没有说清你是哪家公司：结构化数据、指向你其他主页的链接、处处一致的名称。它会列出和你重名、可能被引擎与你混淆的网站，并起草可直接粘贴的 JSON-LD。免费，无需项目（[详情](docs/identity.md)）。
- **Markdown 副本。** `marmalade twins --from dist` 在每个页面旁边写一份纯 Markdown 副本（`/pricing` 对应 `/pricing.md`），这是 AI 机器人和智能体最容易读的文本。它也能直接处理线上网站，打印 Netlify、Cloudflare、Vercel、Next.js、nginx 或 GitHub Pages 的配置方法，并检查 GPTBot 能否拿到这些副本（[详情](docs/twins.md)）。
- **放行回答类机器人的 robots.txt。** `marmalade robots yoursite.com` 会起草你的 robots.txt，用最小的改动让回答问题的机器人能读取网站。你为其他爬虫写的规则全部保留，是否屏蔽只收集训练数据的机器人由你决定。免费，无需项目。
- **把修复写进网站代码。** `marmalade fix yoursite.com --dry-run` 显示它会往网站代码仓库里写什么：robots.txt、llms.txt、llms-full.txt、IndexNow 密钥、身份 JSON-LD 和拉取请求检查，每一项只在配置里没有让位置存疑的设置时才写。去掉 `--dry-run`，它会写到一个新的 git 分支上。它从不提交，也从不推送；`marmalade fix --undo` 可撤销上一次运行（[用法](docs/fix.md)）。免费。
- **盯着你的网站。** `marmalade watch yoursite.com` 运行免费的网站检查，并说明自上次运行以来发生了什么变化：哪一项现在不通过了或变得更糟，哪一项又通过了。`--cron`、`--launchd`、`--windows` 或 `--github` 会打印或写出每日定时任务，警报发到你设置的 Slack、Discord 或 Teams webhook（[用法](docs/watch.md)）。
- **一次处理多个网站。** `marmalade audit --batch sites.txt --csv scores.csv` 给文件里的每个网站打分，每个网站写一行。`marmalade indexnow` 会告诉 Bing 以及读取 IndexNow 的引擎，某个页面是新增的或有改动（[两者都见检查说明](docs/audit.md)）。
- **Bing 和 Google 怎么说。** `marmalade webmaster` 读取你从 Bing Webmaster Tools 的 AI Performance 报告和 Search Console 的生成式 AI 报告里下载的导出文件：引用次数、AI 执行过的搜索、AI 展示次数。每个页面都和你追踪到的回答并排列出，Bing 里你还没追踪的搜索会附上添加它们的命令（[怎么做](docs/webmaster.md)）。
- **需求。** `marmalade volume` 估算人们就你追踪的每个主题和每个品牌询问 AI 工具的频率，约一美分。更热门的主题会把相应的行动在计划中排得更靠前。
- **你网站上的 AI 机器人。** `marmalade traffic access.log` 读取你自己的服务器日志：哪些 AI 机器人读了哪些页面，它们在哪里遇到错误，以及有多少人从 AI 回答来到你的网站。手头没有日志的话，可以给它 Google Analytics 4、Plausible、Fathom、Matomo 或 Simple Analytics 的来源或引荐来源 CSV。免费，日志里的任何内容都不会发送到任何地方（[如何获取日志](docs/traffic.md)）。
- **工作见效的证明。** `marmalade proof` 列出你发布过的每个页面、相关问题在发布前后的可见度，以及当时和现在回答里的原话。报告在靠前的位置展示这些内容，还用热力图按问题和引擎显示 AI 在哪里提到你。
- **对手，以及他们靠哪些网站胜出。** `marmalade rivals` 显示每个竞争对手占住了哪些问题、哪些页面帮他们赢下这些问题。`marmalade outreach` 列出回答引用的第三方网站、它们提到你的频率，以及针对每个网站该采取的动作。
- **可分享的卡片。** `marmalade card` 根据你的回答画出一张“AI 提到了谁”的图片，你的品牌用橙色标出。`--wins` 为最新一次扫描中某个引擎提到你、而上一次没有的每个问题各做一张，`--animate` 生成一张你的份额随扫描逐次变化的动态图表（装有 Chrome 和 ffmpeg 时可输出 MP4 和 GIF）。免费。
- **README 徽章。** `marmalade badge` 生成一枚徽章，显示有多少 AI 回答提到了你，定时扫描会让它保持最新。`marmalade audit yoursite.com --badge` 会打印一枚带有你的 AI 就绪得分的徽章。两者都免费。
- **编程智能体和路由模型当作引擎。** 在 `engines` 里加上 `claude_code`、`codex` 或 `gemini_cli`，同样的问题就会发给你机器上的那个智能体，这样，开发者工具就能知道编程智能体会不会推荐自己。加上 `api:` 和模型名，问题就会通过你自己的路由密钥发给该模型。这两类回答都和应用的回答分开列出（[怎么做](docs/own-key.md)）。
- **可以点击的报告。** `marmalade ui` 会把报告作为你自己电脑上的一个页面打开：修改行动的状态、添加问题或竞争对手、更新计划、运行站点检查，全部免费。扫描和草稿仍留在终端里，并标明价格（[用法](docs/ui.md)）。
- **你的数据就是文件。** `marmalade export` 会把数字、计划和每条已存的回答写成 CSV，`marmalade report --md` 会写出一份简短的 Markdown 版本，可用于拉取请求或 wiki。
- **多个客户。** [Agency Mode](#agency-mode) 在一个文件夹里运营全部客户。不用它时，`marmalade overview` 会读取每个客户的项目文件夹，汇总成一个页面。
- **可以筛选的报告。** 问题表可以按主题、提问者和引擎自行筛选，搜索框能在问题和它们下面的回答里找到某个词。
- **用你的语言写的报告。** 报告的标签和句子也有中文、西班牙语、法语、德语、葡萄牙语和日语版本，依据 marmalade.toml 中的 `language` 或 `[report] language`。
- **一个项目覆盖多个国家。** 给某个问题设置自己的 `country`（和 `language`），它就会以该国买家的身份提问；报告按国家拆分数据，问题表也可以按国家筛选。同样的措辞在两个国家是两个问题。
- **你已有的问题。** `marmalade add-prompt --from export.csv` 会导入从其他追踪工具或电子表格导出的清单。`marmalade suggest --from calls.txt` 会把销售通话记录或客服工单交给你的智能体，让它用买家自己的话整理出他们会问的问题。

## Agency Mode

在一个文件夹里为你的客户开展 AI 搜索业务。把本页开头的代理机构那一行粘贴给编程智能体，或者自己运行 `marmalade agency setup`：它会询问机构名称、联系方式、品牌色、标志和第一批客户，起草这些客户的项目，提议做首次扫描，然后打开 HQ。

`marmalade agency init` 只搭建工作区。`agency add` 根据首页设置每个客户（单个网站，或你全部客户的 CSV）。`agency pitch prospect.com` 做一页用于销售会谈的快照：AI 提到对方的频率、AI 转而提到了谁，以及能改变现状的三项工作。`agency run` 在你设定的月度上限和单客户上限内扫描所有活跃客户，花钱之前会先问你。客户报告带有你的标志、品牌色和联系方式，可以打印成 PDF；设置 `whitelabel = true` 后，“Made with Marmalade”那一行也会去掉。`agency schedule` 每周一在上限内运行所有客户，并把 HQ 的摘要发到你的 Slack、Discord 或 Teams。`agency monthly` 为每个客户写一份两页的月报，`agency portal` 为每个客户生成一个挂在不公开链接上的页面，`agency deck` 把一次提案做成六页幻灯片。`agency prospects "dentist" --city Austin` 列出某个类别里被 AI 漏掉的商家，它们就是你的销售线索。不用终端？[代理机构模板](https://github.com/AlexjComeau/marmalade-agency-template)在 GitHub 的服务器上完成全部运行，在浏览器里设置。

`agency hq` 生成 HQ，也就是代理机构周一早上看的仪表盘：所有客户的可见度走势、每个客户与其头号对手的对比、哪些客户需要你（紧急的排在前面）以及每个客户依据哪条规则被列入（确实下滑、事实错误、扫描过期、没有任何发布、续约临近却不见提升）、每个引擎的覆盖情况、续约、预算、整个客户组合及其趋势，还有工作看板：按阶段列出每个客户的工作，并显示每位负责人的工作量。`marmalade agency demo --open` 免费生成一个有 8 个客户的虚构代理机构。[指南](docs/agencies.md)。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/agency-hq-dark.png">
    <img src="docs/agency-hq-light.png" width="900" alt="演示代理机构的 HQ：关键数字、每个客户的可见度走势、每个客户与其头号对手的对比，以及需要关注的客户">
  </picture>
</p>

## 在你的智能体中使用

`marmalade init` 在设置项目时会连接你的 AI 智能体。它会写入 Claude Code、Cursor 和 VS Code 在打开文件夹时读取的 MCP 设置（MCP 是智能体调用工具的标准方式），以及一个 `AGENTS.md`，告诉任何智能体哪些命令要花钱。对已有项目，`marmalade connect` 做同样的事；`marmalade connect --client NAME` 会为 Codex、Gemini CLI、Zed 等其他智能体写入设置（[docs/install.md](docs/install.md)）。智能体需要的每条命令都支持用 `--json` 输出 JSON。服务器还把插件的常用流程作为 MCP prompts 提供，把报告、计划和事实作为 resources 提供；`marmalade schema` 用一份 JSON 文档向智能体描述每一条命令。对于其他 MCP 客户端，请自行添加服务器：

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

这个服务器已收录在官方 [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade)（名称 `io.github.AlexjComeau/marmalade`）和 [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade) 上。

插件提供同样的工具，另外增加七条命令：`/marmalade:setup`、`/marmalade:site-check`（对你网站的免费检查）、`/marmalade:report`、`/marmalade:next-action`、`/marmalade:build-page`，以及面向代理机构的 `/marmalade:monday` 和 `/marmalade:pitch`。每条命令都需要先安装 Marmalade。

| 智能体 | 安装 |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`，然后 `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`，然后在 `/plugins` 中安装 Marmalade |
| Cursor | 把 [plugin](plugin/) 文件夹复制到 `~/.cursor/plugins/local/marmalade`，然后运行 Developer: Reload Window。下面的按钮只添加 MCP 服务器。 |
| 其他智能体 | `npx skills add AlexjComeau/marmalade` 会安装下面的七个技能（需要 Node.js 22.20 或更高版本） |
| 任何其他智能体（只装 MCP 服务器） | 先运行 `marmalade connect --list`，再在你的项目里运行 `marmalade connect --client NAME` |
| 安装链接 | [VS Code、Kiro、Cursor、LM Studio 和 Goose](docs/install.md#install-links)：链接会添加 MCP 服务器，之后你再填上项目文件夹 |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="将 Marmalade 的 MCP 服务器添加到 Cursor" height="32"></a>

### 面向智能体的技能

| 技能 | 你的智能体可以用它做什么 |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | 设置追踪、为首次扫描报价、在你同意后运行、阅读报告 |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | 检查 AI 机器人能否读取你的网站，并修复阻挡它们的问题。免费 |
| [ai-identity-check](plugin/skills/ai-identity-check/SKILL.md) | 检查首页是否说清了你是哪家公司，并起草 JSON-LD。免费 |
| [ai-markdown-twins](plugin/skills/ai-markdown-twins/SKILL.md) | 检查或生成给 AI 机器人读的页面 Markdown 副本。免费 |
| [ai-webmaster-reports](plugin/skills/ai-webmaster-reports/SKILL.md) | 从你下载的导出文件里读取 Bing 和 Google 自家的 AI 数据。免费 |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | 从你的日志中查看哪些 AI 机器人来访，以及谁从 AI 回答来到你的网站。免费 |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | 把一个你丢掉的问题变成简报、页面和经过检查的草稿 |

没有 Node.js 22？把 [plugin/skills](plugin/skills/) 中的文件夹复制到你的智能体的技能文件夹，例如 Claude Code 在项目里的 `.claude/skills/`。

这些工具可以设置项目、读取已存的回答、推进计划、写简报和检查草稿。它们还可以运行网站检查、把你的网站和竞争对手的网站比较、说明自上次 `marmalade watch` 以来的变化，以及显示 `marmalade fix` 会写什么（不实际写入）。网站检查在任何文件夹里都能运行，不需要项目；`start_project` 可以为没有终端的智能体创建项目。`/marmalade:build-page` 会写出页面，只有在你同意时才会把它作为拉取请求提交。回复的长度是为模型控制过的，长列表一次只返回一页；没有任何 MCP 工具会花钱。付费命令传到智能体手里时会标明是付费的，智能体只有在告诉你价格、并得到你的确认后，才会运行它。`get_report` 会把报告的数字和它写出的报告页面路径交给智能体，这样智能体就能告诉你报告在哪里，或者替你打开它。其他客户端的设置和完整工具列表：[docs/agent.md](docs/agent.md)。

## 费用

使用编程智能体，除了你已有的套餐，不花任何钱。要追踪买家使用的应用，你只需为调用向 Treg 付费，没有其他费用。下面是 `marmalade doctor`（设置检查）和 `--dry-run` 使用的每条回答的估算价：

| 引擎 | 每条回答 |
| - | - |
| Google AI Mode、Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

前六个引擎各问 50 个问题，共 300 条回答，每次扫描约 $1.12。每周一次，每月约 $4.80；每天一次，每月约 $34。Claude 默认关闭，因为一条 Claude 回答的费用比其他六个引擎加起来还多。Treg 会报告每次调用的实际费用，Marmalade 会把它和对应的回答一起保存。`marmalade.toml` 中的 `max_cost` 为一次扫描设上限：只有估算价仍在上限之内，才会发起调用。2026 年 11 月 26 日用真实调用测得的价格，以及每个引擎对应的 Treg 工具，见 [docs/engines.md](docs/engines.md)。

有五条命令可能会花钱，每一条在发起任何调用之前都会说明费用，以及由谁收费：

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan、run、volume、init --site 和 draft 可能会花钱，并会先说明费用以及由谁收费。编程智能体不产生 Treg 费用：它用你自己的套餐。其他所有命令和所有 MCP 工具都是免费的，max_cost 为每次扫描设上限。">
  </picture>
</p>

Claude 是付费追踪工具收费最高的引擎。Jam 把它作为附加项出售。按 2026 年 11 月 26 日 Jam 价格计算器显示的每一档规模，Marmalade 七个引擎的全部费用都低于那一项附加费用：

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="在七个引擎上每隔一天问一次每个问题的月费用。50 个问题：Jam $282，Marmalade $66。200 个问题：Jam $591，Marmalade $262。400 个问题：Jam $1,003，Marmalade $525。每种情况下，Marmalade 的全部费用都低于 Jam 仅 Claude 附加项的费用。">
  </picture>
</p>

## 与托管型追踪工具对比

下面是 Jam、Peec AI、OtterlyAI 和 Profound 在各自网站上列出的内容（2026 年 11 月 26 日读取），与 Marmalade 的做法对比。逐个套餐、逐项功能并写明每款产品名称的完整对比，见 [docs/compare.md](docs/compare.md)。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="同样的追踪，每月：Jam Starting out $144，Marmalade 约 $4.80；Peec AI Starter $95，约 $7.40；OtterlyAI Standard 189 欧元，约 $26。价格读取于 2026 年 11 月 26 日。">
  </picture>
</p>

| | Marmalade | 托管型追踪工具 |
| - | - | - |
| 价格 | API 调用费：每周在六个引擎上问 50 个问题，每月约 $4.80 | 订阅制：按它们列出的套餐，每月 €29 到 $974，或需报价 |
| 你的数据 | 每条回答的完整内容，存在你机器上的一个 SQLite 文件里 | 在它们的云端 |
| Claude | 按成本价，每条回答约 6.5 美分 | 附加项、三倍额度，或仅限 Enterprise |
| 你网站上的 AI 机器人 | 来自你自己的服务器日志，免费 | Peec AI、OtterlyAI 和 Profound 已包含 |
| 主题需求 | AI 搜索量，每次刷新约一美分 | Peec AI 和 Profound 已包含 |
| 页面工作 | 一份简报、按需的第一稿、草稿检查，由你的智能体提交拉取请求 | Jam 和 Profound 替你起草页面 |
| 智能体 | MCP 服务器、七个智能体技能、Claude Code、Codex 和 Cursor 插件、`--json` 输出、AGENTS.md | 四家都有 MCP |
| 团队登录、AI 购物 | 未开发 | 四家都有登录；购物功能在 Peec AI 和 Profound |
| 源代码 | 开源，MIT | 闭源 |

## 其他开源工具

要免费看看 AI 怎么说你，Marmalade 不是唯一的办法。

另外三个可以自己托管的追踪工具：

- **[Elmo](https://github.com/elmohq/elmo)**（MIT）：一个 Web 应用，每天多次提问，把每条回答存进 PostgreSQL。由一个抓取服务读取 ChatGPT、Gemini 和 Google 的应用。
- **[Limelit Open](https://github.com/limelit-co/open)**（Apache-2.0）：一个单独的程序，带仪表盘、MCP 服务器和一个 SQLite 文件。用一个 API 密钥就能开始，抓取器再补上 Copilot 和 Google 的 AI 回答。
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)**（MIT）：面向 ChatGPT、Gemini、Google AI Mode 和 Perplexity 的仪表盘、命令行和 MCP 服务器，回答通过 Bright Data 收集。结果默认留在你的浏览器里。

更多追踪工具，以及网站侧的免费工具，见 [docs/alternatives.md](docs/alternatives.md)。

## 我为什么做它

我是一名 GTM 工程师。几个月来，我每周都向所有主流 AI 引擎（ChatGPT、Claude、Gemini、Perplexity、Copilot 和 Google 的 AI）提出买家会问的问题，看它们提到了谁、引用了哪些页面，以及 AI 搜索流量从哪里来。每一轮都让我学到一些东西，我也一直在改进方法：更好的问题，更严格地判断什么才算一次提及，以及更清楚地排出先修什么。

在这几个月里，越来越多的公司开始把这件事当作服务来卖。在我看来，其中大多数的定价让年轻公司难以企及。可这背后的工作其实就是一组 API 调用，小规模的设置每月只要几美元，上面的表格已经说明了这一点。所以我做了 Marmalade，让它的花费正好就是这些。它在你的机器上运行，把每条回答保存在你能打开的文件里，并把回答变成一份简短、有优先级的修复清单。我为那些没法为昂贵的 AEO 服务买单、却仍想把这件事做好的团队做了它。它免费开源，你只需为 API 调用付费。

如果你也在搭建增长系统，我很想听听你在追踪什么。你可以在 [GitHub](https://github.com/AlexjComeau) 上找到我。

## 哪些内容会离开你的机器

Marmalade 没有自己的服务器，没有账户，也没有遥测。你的问题发往哪里，取决于你怎么提问：

- 你机器上的编程智能体会把它们发给它的厂商（Anthropic、OpenAI 或 Google），使用的是你在该智能体上的账户。不会附带 Marmalade 的任何密钥。
- 使用 Treg 密钥时，你的问题、国家和语言会发给 Treg，由 Treg 转给每个引擎。
- 打分会把问题、回答、品牌名称和你的事实文件通过 Treg 发给 Jev。
- `init --site` 会读取你的首页，`volume` 会发送你的主题和品牌名称，只有在你设置了 webhook 时，Slack、Discord 或 Teams 才会收到消息。
- `draft` 会把页面简报和你的事实文件通过 Treg 发给 Claude，或发给你机器上的编程智能体，而且只在你运行它时。
- 你以 `api:MODEL` 指定的引擎，通过你自己的路由服务、用你的密钥提问：这些问题发给该路由服务，不经过 Treg（[怎么做](docs/own-key.md)）。

其余一切都留在你的机器上。完整列表见 [SECURITY.md](SECURITY.md)；[PRIVACY.md](PRIVACY.md) 是隐私说明：哪些内容会离开你的机器、哪些会被保存以及保存在哪里（英文）。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="你的问题有三种提问方式：通过你的编程智能体发给它的厂商（用你的账户），通过 Treg 发给买家使用的应用，或通过你自己的路由服务。回答再回到本地数据库。打分、搜索量和 init --site 会多发送一点内容，Slack、公开网页和服务器日志是可选的，并且没有 Marmalade 服务器、账户或遥测。">
  </picture>
</p>

想要各个应用自己的回答？Treg 的更多资料：

- [treg.to/pricing](https://treg.to/pricing) - 每次调用的费用
- [treg.to/docs](https://treg.to/docs) - 密钥和调用如何运作
- [treg.to/mcp/](https://treg.to/mcp/) - 在你的智能体里使用 Treg 的全部工具，不限于上面这九个
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - Treg 关于用这些工具做增长工作的指南

## FAQ

**有没有免费、开源的付费 AI 可见度追踪工具替代品？** 有。Marmalade 采用 MIT 许可证，在你的机器上运行，无需订阅。你只需为 API 调用付费。更多开源工具见 [docs/alternatives.md](docs/alternatives.md)。

**在 AI 搜索里追踪品牌可见度要花多少钱？** 用 Marmalade 配合你已有的编程智能体，除套餐外不花钱。要追踪买家使用的应用，在六个引擎上问 50 个问题，每次扫描约 $1.12：每周一次每月约 $4.80，每天一次每月约 $34。没有订阅费，花的只是 API 调用费，每次扫描运行前都会显示价格。

**ChatGPT 推荐了哪些竞争对手而不是我们？** Marmalade 的报告按问题列出每个引擎提到了哪些品牌。`marmalade discover` 列出引擎反复提到、而你还没追踪的名称，`marmalade why ID` 显示引擎引用的页面有哪些内容是你的页面没有的。

**规模更大时，费用对比如何？** 随着规模增长，差距会缩小。每天问 1,000 个问题时，API 费用就是一笔实实在在的钱。所有套餐、对比方法，以及付费追踪工具的价格买到而 Marmalade 做不到的东西，见 [docs/compare.md](docs/compare.md)。

**AI 的回答每次都不同，数字还可信吗？** 请连同噪声区间一起读。每个可见度数字都带有一个区间，区间之内的变动只是偶然。

更多问题，包括 Windows：[docs/faq.md](docs/faq.md)。出问题时：[docs/troubleshooting.md](docs/troubleshooting.md)。

## 文档

| 从这里开始 | 真正用起来 | 参考 |
| - | - | - |
| [上手十分钟](docs/quickstart.md) | [每天在 Slack、Discord 或 Teams 收到报告](docs/slack.md)、[Agency Mode](docs/agencies.md) | [所有命令](docs/commands.md)、[Tab 补全](docs/completion.md)、[与你的版本对应的指南](docs/docs-command.md) |
| [从回答到页面](docs/next-steps.md) | [按计划运行](docs/schedule.md)、[拉取请求门禁](docs/gate.md)、[每日监视](docs/watch.md) | [所有配置项](docs/configuration.md) |
| [FAQ](docs/faq.md) 和[术语表](docs/glossary.md) | [在你的智能体中使用](docs/agent.md)、[添加到你的智能体](docs/install.md)、[在 Muse 中使用](docs/muse.md) | [数字如何计算](docs/scoring.md)、[基准对比](docs/benchmark.md) |
| [故障排查](docs/troubleshooting.md) | [付费追踪工具的费用](docs/compare.md)、[其他开源工具](docs/alternatives.md) | [引擎和费用](docs/engines.md)、[它是如何构建的](docs/architecture.md)、[AI 选了哪些软件包](docs/picks.md) |
| [一份真实的示例报告](examples/live-report/)、[AI 提到了谁](examples/who-gets-named/) | [你网站上的 AI](docs/traffic.md)、[有效果吗](docs/impact.md)、[可以点击的报告](docs/ui.md)、[写进代码的修复](docs/fix.md) | [AI 智能体操作手册](AGENTS.md) |
| [添加问题包或其他扩展](CONTRIBUTING.md) | [网站检查和 AI 就绪得分](docs/audit.md)、[引擎眼中的你](docs/identity.md)、[Markdown 副本](docs/twins.md) | [Bing 和 Google 的 AI 数据](docs/webmaster.md) |

## Marmalade 止步于哪里

Marmalade 提供计划、简报、给你的智能体的说明、你要求时的第一稿，以及草稿检查。页面由你、撰稿人或你的智能体来完成，只有在你同意时，你的智能体才会提交拉取请求。报告是一个你打开的文件，定时任务靠 cron、launchd、Windows 任务计划程序或 GitHub Action。`marmalade fix` 把文件写进网站代码仓库，到此为止：它不提交、不推送，也不部署。

## 项目中的文件

`marmalade.toml` 列出你的品牌、竞争对手、引擎和问题，每个问题是一个 `[[prompt]]` 条目。`facts.md` 保存关于你产品的真实情况，这样错误的回答才能被发现。`marmalade.db` 保存所有被问过和被回答过的内容，`marmalade export` 会把它导出为 CSV。你加入的任何密钥，无论是 Treg 的还是你的路由服务的，都保存在 `.env` 中。

[快速开始](docs/quickstart.md) - [故障排查](docs/troubleshooting.md) - [更新日志](CHANGELOG.md) - [参与贡献](CONTRIBUTING.md) - [安全](SECURITY.md) - [隐私](PRIVACY.md) - MIT 许可。
