<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade：查明 AI 向你的买家推荐了哪些品牌。">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;简体中文&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center"><sub>这是一份译文。当前版本是<a href="README.md">英文 README</a>。</sub></p>

<p align="center">由 <a href="https://github.com/AlexjComeau">Alex Comeau</a> 开发</p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="测试"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="MIT 许可证"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 或更高版本">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="无依赖">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="回答由 Jev 1.14 评分"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Glama 上的 Marmalade"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/">演示报告</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">文档</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">对比</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">更新日志</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">讨论区</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## 别再为 AEO / GEO 花几百美元了。

**Marmalade 会把买家会问的问题抛给 ChatGPT、Gemini、Perplexity 和另外四个 AI 引擎，让你看到它们推荐了哪些品牌。** 然后它给你一份按优先级排序的计划，列出要写或要修的页面，让这些引擎也点名你。不用密钥也能开始：通过你已有的编程智能体（Claude Code、Codex 或 Gemini CLI）提问，想要各应用自己的回答时再加上密钥。

在 Claude Code 里从头到尾完成设置（1:37）：

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

在 AEO（答案引擎优化）方面，它是 Profound、Peec AI 和 Jam 的开源替代品。它在你自己的机器上运行，保存每一条回答。通过你的编程智能体做第一次查看，除了你已有的套餐外不花任何钱。要追踪买家使用的应用，你只需为 API 调用付费：每周在六个引擎上各问 50 个问题，每月约 **$4.80**。Jam 的入门套餐为同样的追踪标价每月 $144（[所有套餐对比](docs/compare.md)）。

使用 Treg 或 OpenRouter 密钥时，每条回答都由 [Jev](docs/judging.md) 评分，每条约 $0.0001。Jev 是 TypeSafe 的决策模型。它判断回答真正指的是哪些品牌，以免常用词或与你同名的其他公司被算作你的。它还会评分回答如何描述每个品牌、推荐了哪一个，以及是否说对了你的事实。Jev 只返回标签和概率，从不写文字。

<p align="center">
  <img src="docs/demo.gif" width="800" alt="一条命令生成示例项目，然后打开报告：得分、趋势线和排行榜">
</p>

安装之前先看看效果：[演示报告](https://alexjcomeau.github.io/marmalade/)，或者
[PostHog 的一份真实报告](https://alexjcomeau.github.io/marmalade/posthog/)（[它的文件](examples/live-report/)），
它来自五个引擎的 118 条回答，花费 20 美分。还有几张卡片，展示了在产品分析、CRM 和邮件营销方面
[AI 点名了谁](examples/who-gets-named/)。

## 开始使用

**交给你的智能体。** 把一行字粘贴到 Claude Code、Codex、Cursor 或任何编程智能体里：

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

你的代理机构在卖 AI 搜索服务？

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

智能体会安装 Marmalade，问你几个问题，然后打开你的报告；如果是代理机构，则打开已有第一批客户的 HQ。开始时不需要账户、不需要卡、也不需要密钥。它遵循的步骤在 [AGENTS.md](AGENTS.md) 里。

不用终端？[这个模板](https://github.com/AlexjComeau/marmalade-template)在 GitHub 的服务器上每周运行 Marmalade，全程在浏览器里设置。

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

没用过 pipx？[先安装它](https://pipx.pypa.io)。如果用 uv：`uv tool install marmalade-ai`。之后用 `pipx upgrade marmalade-ai` 升级，用 `pipx uninstall marmalade-ai` 卸载。Windows 的说明见 [FAQ](docs/faq.md)。

1. **免费检查你的网站。** `marmalade audit yoursite.com` 会检查 AI 爬虫能否读取你的网站。无需密钥，无需项目。
2. **选择 Marmalade 怎么提问。** 没有 Marmalade 账户，三种方式可以在同一个项目里混用。

   | | 回答来自 | 费用 |
   | - | - | - |
   | **你的编程智能体**：Claude Code、Codex 或 Gemini CLI | 智能体自己的模型，依据它所掌握的知识 | 除你的套餐外没有其他费用，无需密钥 |
   | **一个 [Treg](https://treg.to) 密钥** | 买家使用的应用：ChatGPT、Gemini、Perplexity、Google AI Mode 和 AI Overviews、Copilot、Claude | 按回答计费，多数不到一美分 |
   | **你自己的路由密钥**：OpenRouter 或你自己的 | 通过 API 调用任意模型 | 按你的路由服务的价格 |

   编程智能体的回答不是 ChatGPT 应用的回答，所以报告把它们分开列出。只有 Treg 密钥能触达应用本身（[每种方式测的是什么](docs/own-key.md)）。
3. **设置并做一次初步查看。** `marmalade start yoursite.com` 会查看你有什么。已登录 Claude Code、Codex 或 Gemini CLI 但没有密钥时，它会提议使用该智能体（也可以用 `--engine claude_code`、`codex` 或 `gemini_cli` 直接指定）；有 Treg 密钥时，它会要求你输入密钥，输入内容不会显示，并把密钥保存在项目的 `.env` 文件中。你确认后，它会根据你的首页起草竞争对手和约 25 个问题。然后它会提供一次初步查看：用你的智能体问 10 个问题，或者有密钥时在 ChatGPT、Google AI Overviews 和 Perplexity 上问 10 个问题，约 5 美分。每个花钱的步骤之前它都会先询问你，最后会打开你的报告。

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

   `marmalade run` 会先打印价格，并在 marmalade.toml 的 `max_cost` 处停下。`marmalade schedule` 把它放到定时器上：一行 cron、一个 macOS launchd 任务、一个 Windows 计划任务，或者一个 [GitHub Actions 工作流](examples/scheduled-scan/marmalade.yml)，后者在你的电脑关机时也能运行。在 `.env` 中加入 Slack、Discord 或 Teams 的 webhook，每次运行都会把核心数字发到那里（[两分钟设置](docs/slack.md)）。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="五个步骤及其命令：设置（init、doctor）、扫描（scan）、阅读（report、changes）、修复（plan、why、verify）、重复（run、schedule、slack）。">
  </picture>
</p>

还没有密钥？`marmalade demo --open` 会生成一个虚构项目并打开它的报告。在项目中直接运行 `marmalade`，它会告诉你当前进展和下一步该运行什么。[你的头十分钟](docs/quickstart.md)会带你走完每一步，包括每一步如何手动完成。产品自己的用词，例如初步查看、计划和简报，都在[术语表](docs/glossary.md)中有定义。

## 工作原理

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="你的问题有三种提问方式：你已有的编程智能体，无需密钥；Treg 密钥，用于买家使用的应用，例如 ChatGPT、Gemini 和 Google；或你自己的路由密钥，通过 API 调用任意模型。每条回答都存储在你的机器上。根据这些回答，你会得到报告、计划和一个供你的智能体使用的 MCP 服务器。">
  </picture>
</p>

Marmalade 按你选择的方式提出每个问题，并把完整回答存储在你的机器上。从得分到计划，其余一切都由这些已存的回答得出，报告会说明每条回答是怎么问的：应用（App）、API 或编程智能体（Coding agent）。使用 Treg 或 OpenRouter 密钥时，每条回答只由 Jev 评分一次，模型的版本会和评分一起存储（[它被问了什么，逐字列出](docs/judging.md)）。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start 用一次调用（不到一美分）读取你的网站，起草 5 个主题，每个主题 5 种问法。展开一个主题 agency crm：点出你所在细分领域的问法、一个具体场景、“best”式问法、聊天式问法和一个怎么做的问题。没有任何问题提到你或竞争对手。">
  </picture>
</p>

## 你能得到什么

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="基于演示数据的 marmalade 报告：一句话摘要、前三项行动、可见度、引用占比、平均排名、趋势线和排行榜">
  </picture>
</p>

### 三个数字

| 指标 | 含义 |
| - | - |
| 可见度 | 点名你的回答所占的比例 |
| 引用占比 | 链接到你网站的回答所占的比例 |
| 平均排名 | 在你被点名时，你在所追踪品牌中的位置 |

可见度 40% 的意思是，每 100 条计入的回答中有 40 条点名了你。每次扫描的回答都会有差异，所以每个数字都带有一个噪声区间，小于该区间的变动会被标为“在噪声范围内”。点名了你或某个竞争对手的问题仍会被提问，但不计入得分，所以数字只来自任何品牌都有可能被点名的问题。每个数字都由这样的回答得出（[详细算法](docs/scoring.md)）：

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="一条虚构的 AI 回答，针对“小型代理公司最好的 CRM”，点名了三个品牌，Lumen 排第二，引用了 Lumen 自己网站上的一个链接，并对语气做了评分，以及它如何计入可见度、引用占比和平均排名。">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="在 118 条回答上可见度为 43%，误差带为正负 9 个百分点，即 34% 到 52%。与下一次扫描相比，47% 在噪声范围内，58% 是真实变化。回答越多，误差带越窄：25 条时正负 19，118 条时正负 9，300 条时正负 6。">
  </picture>
</p>

### 谁被点名，以及怎么被点名

- **排行榜。** 与你选定的竞争对手对比，附带每个品牌的声量份额、趋势线，以及按引擎、主题、问题、买家阶段、提问者和受众的细分。
- **从第一份报告起就有竞争对手地图。** 它显示每个主题下回答点名了谁，包括你还没追踪的名称。`marmalade discover` 会列出这些名称，`marmalade add-competitor` 通过重新读取你已有的回答来追踪其中一个，所以不会再提任何问题。
- **AI 如何描述你。** 每个引擎写的关于你的最新一句话，并排显示，附有每次提及的语气。点名你的回答会对照你的 `facts.md` 检查，错误的价格、错误的套餐，或者对另一个产品的描述都会被标出。
- **你的细分领域与其余部分。** 设置 `niche`，或者让 Marmalade 从你的问题中识别，报告就会把你的数字拆成点名该领域的问题和其余问题两部分。
- **回答本身。** 在报告中打开任一问题，就能读到每个引擎说了什么，所有被追踪的品牌都有标记，还有它引用的页面，按类型分组：你的网站、竞争对手的网站、评测网站、社区和文档。

### 要修什么

`marmalade analyse` 把回答变成计划：按优先级排序的行动，共五类。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="回答可能显示的五种情况各对应一类行动（写一个页面、修一个页面、网站设置、获得收录、加入讨论串）。计划按涉及回答的比例排序，被拒之门外的 AI 爬虫排在最前。">
  </picture>
</p>

每项行动都会说明背后有多少条回答，并附带可以交给你自己的智能体的说明。`marmalade next` 会告诉你现在值得做什么。`marmalade brief ID` 会根据回答和引擎引用的页面写出一份页面简报：谁取代你被点名、那些页面有哪些你的页面缺少的内容、一份大纲，以及你可以使用的事实。你的智能体或撰稿人来起草页面，或者由 `marmalade draft ID` 根据简报和你的事实写出第一稿，通过 Treg 或你电脑上的编码智能体。草稿检查 `marmalade check draft.md --for ID` 会把任何草稿与简报对照，并列出任何不在你的事实文件中的数字。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="循环：扫描，用 marmalade next 决定，拿到简报，你的智能体写页面，检查草稿，在下一次扫描时验证。">
  </picture>
</p>

`marmalade why ID` 会读取引擎为某个问题引用的页面，列出它们与你的页面有何不同，例如对比表格、FAQ、价格、日期或结构化数据。它显示的是那些页面有什么，不能说明引擎为什么选了它们。页面上线后，用 `marmalade action ID --status shipped --url https://...` 标记它，继续扫描，`marmalade verify` 会告诉你回答是否发生了变化，或者新页面是否被引用了。完整流程，一步一步来：[docs/next-steps.md](docs/next-steps.md)。

### 警报、数据和其他功能

- **警报。** 一个问题在三个引擎上丢失、事实说错或某个引擎宕机，这些内容会排在报告、摘要以及 Slack、Discord 或 Teams 消息的最前面。`marmalade changes` 会打印自上次扫描以来的变化。
- **已存回答里还能读出什么。** 报告还会显示各品牌的提及随时间有多正面、你差一点拿下的问题（引用了你的网站却没提到你，或某个竞争对手只比你多被提到一点）、每个引擎按网站类型从哪里获得回答、引擎依赖的第三方页面以及这些页面把你和谁并列提及，还有自上次扫描以来引用变少的你的页面和首次被引用的竞争对手页面。全部来自你已有的回答，不再多问一次。
- **llms.txt 草稿。** `marmalade llms-txt yoursite.com` 根据你的站点地图和每个页面的标题与描述，写出 AI 智能体最先阅读的关键页面索引。免费，无需项目，是一份发布前需要通读的草稿。
- **需求。** `marmalade volume` 估算人们就你追踪的每个主题和每个品牌询问 AI 工具的频率，约一美分。更热门的主题会把相应的行动在计划中排得更靠前。
- **你网站上的 AI 机器人。** `marmalade traffic access.log` 读取你自己的服务器日志：哪些 AI 机器人读了哪些页面，它们在哪里遇到错误，以及有多少人从 AI 回答来到你的网站。免费，也不会向任何地方发送任何内容（[如何获取日志](docs/traffic.md)）。
- **可分享的卡片。** `marmalade card` 根据你的回答画出一张“AI 点名了谁”的图片，你的品牌用橙色标出。免费。
- **README 徽章。** `marmalade badge` 生成一枚徽章，显示有多少 AI 回答提到了你，定时扫描会让它保持最新。免费。
- **把你自己的编程智能体当作引擎。** 在 `engines` 里加上 `claude_code`、`codex` 或 `gemini_cli`，同样的问题就会发给你机器上的那个智能体，开发者工具由此能看到编程智能体是否推荐它。各自用你自己的套餐，不走 Treg。
- **把你自己的路由密钥当作引擎。** 有 OpenRouter 密钥，或任何兼容 OpenAI 的地址，就在 `engines` 里加上 `api:` 和模型名，问题会用你的账户发给那个模型，不需要 Treg 密钥。这些是 API 回答，和应用里显示的不同，所以报告把它们分开列出。[怎么做](docs/own-key.md)。
- **你的数据就是文件。** `marmalade export` 会把数字、计划和每条已存的回答写成 CSV，`marmalade report --md` 会写出一份简短的 Markdown 版本，可用于拉取请求或 wiki。
- **多个客户。** Agency Mode（`marmalade agency`）在一个文件夹里运营代理机构的全部客户：添加客户、为每个潜在客户做一页快照、带你自己品牌的报告，以及 HQ，告诉你哪些客户需要你、为什么（[指南，英文](docs/agencies.md)）。不用它时，`marmalade overview` 也会把所有客户写成一个页面。
- **可以筛选的报告。** 问题表可以按主题、角色和引擎自行筛选，搜索框能在问题和它们下面的回答里找到某个词。
- **用你的语言写的报告。** 报告的标签和句子也有中文、西班牙语、法语、德语、葡萄牙语和日语版本，依据 marmalade.toml 中的 `language` 或 `[report] language`。
- **一个项目覆盖多个国家。** 给某个问题设置自己的 `country`（和 `language`），它就会以该国买家的身份提问；报告按国家拆分数据，问题表也可以按国家筛选。同样的措辞在两个国家是两个问题。
- **你已有的问题。** `marmalade add-prompt --from export.csv` 会导入从其他追踪工具或电子表格导出的清单。`marmalade suggest --from calls.txt` 会把销售通话记录或客服工单交给你的智能体，让它用买家自己的话整理出他们会问的问题。

## 在你的智能体中使用

`marmalade init` 在设置项目时会连接你的 AI 智能体。它会写入 Claude Code、Cursor 和 VS Code 在打开文件夹时读取的 MCP 设置（MCP 是智能体调用工具的标准方式），以及一个 `AGENTS.md`，告诉任何智能体哪些命令要花钱。对已有项目，`marmalade connect` 做同样的事，智能体需要的每条命令都支持用 `--json` 输出 JSON。对于其他 MCP 客户端，请自行添加服务器：

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

这个服务器已收录在官方 [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade)（名称 `io.github.AlexjComeau/marmalade`）和 [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade) 上。

插件提供同样的工具，另外增加四条命令：`/marmalade:setup`、`/marmalade:report`、`/marmalade:next-action` 和 `/marmalade:build-page`。每一种都需要先安装 Marmalade。

| 智能体 | 安装 |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`，然后 `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`，然后在 `/plugins` 中安装 Marmalade |
| Cursor | 把 [plugin](plugin/) 文件夹复制到 `~/.cursor/plugins/local/marmalade`，然后运行 Developer: Reload Window。下面的按钮只添加 MCP 服务器。 |
| 其他智能体 | `npx skills add AlexjComeau/marmalade` 会安装下面的四个技能（需要 Node.js 22.20 或更高版本） |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="将 Marmalade 的 MCP 服务器添加到 Cursor" height="32"></a>

### 面向智能体的技能

| 技能 | 你的智能体可以用它做什么 |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | 设置追踪、为首次扫描报价、在你同意后运行、阅读报告 |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | 检查 AI 爬虫能否读取你的网站，并修复阻挡它们的问题。免费 |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | 从你的日志中查看哪些 AI 机器人来访，以及谁从 AI 回答来到你的网站。免费 |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | 把一个你丢掉的问题变成简报、页面和经过检查的草稿 |

没有 Node.js 22？把 [plugin/skills](plugin/skills/) 中的文件夹复制到你的智能体的技能文件夹，例如 Claude Code 在项目里的 `.claude/skills/`。

这些工具可以设置项目、读取已存的回答、推进计划、写简报和检查草稿。`/marmalade:build-page` 会写出页面，只有在你同意时才会把它作为拉取请求提交。没有任何 MCP 工具会花钱。付费命令传到智能体手里时会标明是付费的，智能体只有在告诉你价格、并得到你的确认后，才会运行它。`get_report` 会把报告页面和数字交给智能体，因此带有 artifact、画布或预览面板的智能体会直接在那里展示报告。其他客户端的设置和完整工具列表：[docs/agent.md](docs/agent.md)。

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

前六个引擎各问 50 个问题，共 300 条回答，每次扫描约 $1.12。每周一次，每月约 $4.80；每天一次，每月约 $34。Claude 默认关闭，因为一条 Claude 回答的费用比其他六个引擎加起来还多。Treg 会报告每次调用的实际费用，Marmalade 按每条回答存储。`marmalade.toml` 中的 `max_cost` 为一次扫描设上限：只有估算价仍在上限之内，才会发起调用。2026 年 11 月 26 日用真实调用测得的价格，以及每个引擎对应的 Treg 工具，见 [docs/engines.md](docs/engines.md)。

有五条命令可能会花钱，每一条在发起任何调用之前都会说明费用，以及由谁收费：

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan、run、volume、init --site 和 draft 可能会花钱，并会先说明费用以及由谁收费。编程智能体不产生 Treg 费用：它用你自己的套餐。其他所有命令和所有 MCP 工具都是免费的，max_cost 为每次扫描设上限。">
  </picture>
</p>

Claude 是付费追踪工具收费最高的引擎。Jam 把它作为附加项出售。在它的计算器于 2026 年 11 月 26 日显示的每一种规模下，Marmalade 七个引擎的全部费用都低于那一项附加费用：

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="在七个引擎上每隔一天问一次每个问题的月费用。50 个问题：Jam $282，Marmalade $66。200 个问题：Jam $591，Marmalade $262。400 个问题：Jam $1,003，Marmalade $525。每种情况下，Marmalade 的全部费用都低于 Jam 仅 Claude 附加项的费用。">
  </picture>
</p>

## 与托管型追踪工具对比

下面是 Jam、Peec AI、OtterlyAI 和 Profound 在各自网站上列出的内容（2026 年 11 月 26 日读取），与 Marmalade 的做法对比。每个套餐和功能，并点明每个产品，见 [docs/compare.md](docs/compare.md)。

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
| 智能体 | MCP 服务器、四个智能体技能、Claude Code、Codex 和 Cursor 插件、`--json` 输出、AGENTS.md | 四家都有 MCP |
| 团队登录、AI 购物 | 未开发 | 四家都有登录；购物功能在 Peec AI 和 Profound |
| 源代码 | 开源，MIT | 闭源 |

## 其他开源工具

要免费看看 AI 怎么说你，Marmalade 不是唯一的办法。

**想不用 API 密钥先做一次审计，从 Jam 的 [OpenAEO](https://github.com/wespreadjam/openaeo)（MIT）开始。**
它是一个 Claude Code 技能：Claude 的回答它自己获取，ChatGPT、Copilot、Gemini、Google 的 AI Mode 和 Perplexity 的回答由你自己粘贴进去。然后它给回答打分、检查你的网站，并列出要修的地方。仓库里还附有 Jam 的笔记和来自他们客户审计的完整示例。

Marmalade 从这里接手：同样的问题每周在七个引擎上问一遍，替你收集，每条回答都保存下来。

另外三个可以自己托管的追踪工具：

- **[Elmo](https://github.com/elmohq/elmo)**（MIT）：一个 Web 应用，每天多次提问，把每条回答存进 PostgreSQL。由一个抓取服务读取 ChatGPT、Gemini 和 Google 的应用。
- **[Limelit Open](https://github.com/limelit-co/open)**（Apache-2.0）：一个单独的程序，带仪表盘、MCP 服务器和一个 SQLite 文件。用一个 API 密钥就能开始，抓取器再补上 Copilot 和 Google 的 AI 回答。
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)**（MIT）：面向 ChatGPT、Gemini、Google AI Mode 和 Perplexity 的仪表盘、命令行和 MCP 服务器，回答通过 Bright Data 收集。结果默认留在你的浏览器里。

更多追踪工具，以及网站侧的免费工具，见 [docs/alternatives.md](docs/alternatives.md)。

## 我为什么做它

我是一名 GTM 工程师。几个月来，我每周都向所有主流 AI 引擎（ChatGPT、Claude、Gemini、Perplexity、Copilot 和 Google 的 AI）提出买家会问的问题，看它们点名了谁、引用了哪些页面，以及 AI 搜索流量从哪里来。每一轮都让我学到一些东西，我也一直在改进方法：更好的问题，更严格地判断什么才算一次提及，以及更清楚地排出先修什么。

在这几个月里，越来越多的公司开始把这件事当作服务来卖。在我看来，其中大多数的定价让年轻公司难以企及。可这背后的工作其实就是一组 API 调用，小规模的设置每月只要几美元，上面的表格已经说明了这一点。所以我做了 Marmalade，让它的花费正好就是这些。它在你的机器上运行，把每条回答保存在你能打开的文件里，并把回答变成一份简短、有优先级的修复清单。我为那些没法为昂贵的 AEO 服务买单、却仍想把这件事做好的团队做了它。它免费开源，你只需为 API 调用付费。

如果你也在搭建增长系统，我很想听听你在追踪什么。你可以在 [GitHub](https://github.com/AlexjComeau) 上找到我。

## 哪些内容会离开你的机器

Marmalade 没有自己的服务器，没有账户，也没有遥测。你的问题发往哪里，取决于你怎么提问：

- 你机器上的编程智能体会把它们发给它的厂商（Anthropic、OpenAI 或 Google），使用的是你在该智能体上的账户。不会附带 Marmalade 的任何密钥。
- 使用 Treg 密钥时，你的问题、国家和语言会发给 Treg，由 Treg 转给每个引擎。
- 评分会把问题、回答、品牌名称和你的事实文件通过 Treg 发给 Jev。
- `init --site` 会读取你的首页，`volume` 会发送你的主题和品牌名称，只有在你设置了 webhook 时，Slack、Discord 或 Teams 才会收到消息。
- `draft` 会把页面简报和你的事实文件通过 Treg 发给 Claude，或发给你电脑上的编码智能体，而且只在你运行它时。

其余一切都留在项目文件夹中。完整列表见 [SECURITY.md](SECURITY.md)；[PRIVACY.md](PRIVACY.md) 是隐私说明：哪些内容会离开你的电脑、哪些会被保存以及保存在哪里（英文）。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="你的问题有三种提问方式：通过你的编程智能体发给它的厂商（用你的账户），通过 Treg 发给买家使用的应用，或通过你自己的路由服务。回答再回到本地数据库。评分、搜索量和 init --site 会多发送一点内容，Slack、公开网页和服务器日志是可选的，并且没有 Marmalade 服务器、账户或遥测。">
  </picture>
</p>

更多关于 Treg，针对各应用自己的回答：

- [treg.to/pricing](https://treg.to/pricing) - 每次调用的费用
- [treg.to/docs](https://treg.to/docs) - 密钥和调用如何运作
- [treg.to/mcp/](https://treg.to/mcp/) - 在你的智能体中使用 Treg 的每个工具，不止这九种
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - Treg 关于用这些工具做增长工作的指南

## FAQ

**有没有免费、开源的付费 AI 可见度追踪工具替代品？** 有。Marmalade 采用 MIT 许可证，在你的机器上运行，无需订阅。你只需为 API 调用付费。只做一次审计、不想用 API 密钥的话，试试 Jam 的 OpenAEO。更多开源工具见 [docs/alternatives.md](docs/alternatives.md)。

**规模更大时，费用对比如何？** 随着规模增长，差距会缩小。每天问 1,000 个问题时，API 费用就是一笔实实在在的钱。所有套餐、对比方法，以及付费追踪工具的价格买到而 Marmalade 做不到的东西，见 [docs/compare.md](docs/compare.md)。

**AI 的回答每次都不同，数字还可信吗？** 请连同噪声区间一起读。每个可见度数字都带有一个区间，区间之内的变动只是偶然。

更多问题，包括 Windows：[docs/faq.md](docs/faq.md)。出问题时：[docs/troubleshooting.md](docs/troubleshooting.md)。

## 文档

| 从这里开始 | 真正用起来 | 参考 |
| - | - | - |
| [你的头十分钟](docs/quickstart.md) | [每天在 Slack、Discord 或 Teams 收到报告](docs/slack.md) | [所有命令](docs/commands.md) |
| [从回答到页面](docs/next-steps.md) | [按计划运行](docs/schedule.md) | [所有配置项](docs/configuration.md) |
| [FAQ](docs/faq.md) 和[术语表](docs/glossary.md) | [在你的智能体中使用](docs/agent.md)、[在 Muse 中使用](docs/muse.md) | [数字如何计算](docs/scoring.md) |
| [故障排查](docs/troubleshooting.md) | [付费追踪工具的费用](docs/compare.md)、[其他开源工具](docs/alternatives.md) | [引擎和费用](docs/engines.md)、[它是如何构建的](docs/architecture.md) |
| [一份真实的示例报告](examples/live-report/)、[AI 点名了谁](examples/who-gets-named/) | [你网站上的 AI](docs/traffic.md)、[有效果吗](docs/impact.md) | [给 AI 智能体的说明](AGENTS.md) |

## Marmalade 止步于哪里

Marmalade 提供计划、简报、给你的智能体的说明、你要求时的第一稿，以及草稿检查。页面由你、撰稿人或你的智能体来完成，只有在你同意时，你的智能体才会提交拉取请求。报告是一个你打开的文件，定时任务靠 cron、launchd、Windows 任务计划程序或 GitHub Action。

## 项目中的文件

`marmalade.toml` 列出你的品牌、竞争对手、引擎和问题，每个问题是一个 `[[prompt]]` 条目。`facts.md` 保存关于你产品的真实情况，这样错误的回答才能被发现。`marmalade.db` 保存所有被问过和被回答过的内容，`marmalade export` 会把它导出为 CSV。你加入的任何密钥，无论是 Treg 的还是你的路由服务的，都保存在 `.env` 中。

[快速开始](docs/quickstart.md) - [故障排查](docs/troubleshooting.md) - [更新日志](CHANGELOG.md) - [参与贡献](CONTRIBUTING.md) - [安全](SECURITY.md) - [隐私](PRIVACY.md) - MIT 许可。
