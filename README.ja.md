<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade: AIが購入者にどのブランドを勧めているかを調べます。">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;·&nbsp;&nbsp;日本語&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center"><sub>これは翻訳です。最新版は<a href="README.md">英語版README</a>です。</sub></p>

<p align="center"><a href="https://github.com/AlexjComeau">Alex Comeau</a>が開発しました。</p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="テスト"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="MITライセンス"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12以降">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="依存パッケージなし">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="回答はJev 1.14が採点"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="GlamaのMarmalade"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/demo/">デモレポート</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://alexjcomeau.github.io/marmalade/guides/">ガイド</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">ドキュメント</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">比較</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">変更履歴</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">ディスカッション</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## AEO / GEO に何百ドルも払うのは、もうやめましょう。

**Marmaladeは、無料のオープンソースAI可視性トラッカーです。購入者が尋ねる質問をChatGPT、Gemini、Perplexityをはじめとする7つのAIエンジンに投げかけ、どのブランドが推奨されるかを示します。そのうえで、あなたの名前も挙がるようにするために書くべきもの、直すべきものを優先順位付きで示します。**

**あとはエージェントに任せましょう。** Claude Code、Codex、Cursorなどのコーディングエージェントに、次の1行を貼り付けます。

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

およそ15分後、費用$0で、エージェントが次の成果を持って戻ってきます。

| | |
| - | - |
| **AI対応スコアと修正方法** | AIボットがサイトにアクセスして読めるかどうかの最大19項目のチェック、100点満点のスコア1つとスタートアップのサイトの中での位置、作成できる修正すべての下書き。最後に1つのプルリクエストにまとめるチェックリストも付きます |
| **企業情報の確認** | トップページから、エンジンがあなたの会社を特定できるかどうか。同じ名前を使うサイトと、貼り付けるJSON-LDも示します |
| **llms.txtの下書き** | エージェントが最初に読む、主要ページの簡潔な索引。サイトマップから下書きします |
| **Markdown版ページ** | 各ページのMarkdownコピー。AIボットが最も読み取りやすい形式のテキストです |
| **最初の確認** | 購入者が尋ねる質問10個をお使いのコーディングエージェントに尋ね、誰の名前が挙がるかをまとめたレポート |
| **プラン** | 最初に書くべきもの、直すべきもの。各アクションが関係する回答の数で順位を付けます |

アカウントもカードもキーも要りません。最初の確認には、お使いのマシンでサインイン済みのClaude Code、Codex、Gemini CLIのいずれかが必要です。そのエージェントのプランで実行されるため、エージェントは始める前にあなたに確認します。回答はそのエージェント自身のモデルによるもので、ChatGPTアプリの表示とは異なる場合があり、レポートにもそのように表示されます。JavaScriptの実行前に何もテキストが表示されないサイトでは、まずその修正を行い、Markdown版ページはその後になります。アプリ自体の回答が欲しくなったら、キーを追加してください。エージェントがたどる手順は、[AGENTS.md](AGENTS.md)に順を追って書いてあります。

AI検索の仕事を請け負う代理店の方は、代わりに次の行を貼り付けてください。エージェントが最初のクライアントを登録した状態で[Agency Mode](#agency-mode)をセットアップします。

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

Claude Codeでのセットアップを最初から最後まで(1:37):

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

AEO(アンサーエンジン最適化)向けでは、Profound、Peec AI、Jamの代わりになるオープンソースのツールです。お使いのマシンで動作し、すべての回答を保存します。購入者が使うアプリを追跡する場合に支払うのはAPI呼び出しの料金だけで、50個の質問を6つのエンジンに毎週尋ねて、月約**$4.80**です。Jamのエントリープランでは、同じ追跡が月$144と掲載されています([全プランの比較](docs/compare.md))。

<p align="center">
  <img src="docs/demo.gif" width="800" alt="1つのコマンドでサンプルプロジェクトを作成すると、レポートが開きます。スコア、推移グラフ、ランキングが表示されます">
</p>

インストールする前に中身を確認できます。[デモレポート](https://alexjcomeau.github.io/marmalade/demo/)と、[PostHogの実際のレポート](https://alexjcomeau.github.io/marmalade/posthog/)([レポートのファイル一式](examples/live-report/))があります。後者は5つのエンジンからの118件の回答をもとにしていて、費用は20セントでした。プロダクト分析、CRM、メールマーケティングの分野で[AIが挙げる名前](examples/who-gets-named/)を示すカードもあります。

## はじめに

自分で実行する場合は、ターミナルからインストールします。

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

pipxが初めての場合は、[先にpipxをインストールしてください](https://pipx.pypa.io)。uvを使う場合は `uv tool install marmalade-ai` です。アップグレードは `pipx upgrade marmalade-ai`、削除は `pipx uninstall marmalade-ai` です。Windowsに関する注意点は[FAQ](docs/faq.md)にあります。ターミナルを使わない場合は、[テンプレート](https://github.com/AlexjComeau/marmalade-template)を使うと、GitHubのマシン上で毎週Marmaladeを実行できます。設定はブラウザだけで完了します。[代理店向けテンプレート](https://github.com/AlexjComeau/marmalade-agency-template)は、すべてのクライアントについて同じことをします。

bash、zsh、fishのタブ補完: [docs/completion.md](docs/completion.md)。`marmalade docs` は、インストールしたバージョンに付属するガイドを表示します。あなたにもエージェントにも役立ちます: [docs/docs-command.md](docs/docs-command.md)。

1. **サイトのスコアを無料で出します。** `marmalade audit yoursite.com` は、AIボットがサイトを読み取れるかどうかを最大19項目でチェックし、100点満点のスコアを1つ出して、スタートアップのサイト群のうちどれだけがそれより低いスコアかを示します([対象のサイト](docs/benchmark.md))。`--kit fixes` を付けると、作成できる修正すべての下書きを1つのフォルダに書き出し、最後に1つのプルリクエストにまとめるチェックリストも付けます。`--all` を付けるとsitemapのページを最大500件読み(`--pages` で5,000件まで増やせます)、AIボットが読めない、または使えないページを挙げます。`--vs rival.com` は最大4つの他サイトと項目ごとに並べて比較し、`--html` は監査結果を人に渡せる1ページにまとめます([監査について](docs/audit.md))。キーもプロジェクトも不要です。`marmalade gate` は同じチェックをすべてのプルリクエストで実行し、状態を悪化させるものを不合格にします([ゲートについて](docs/gate.md))。
2. **Marmaladeの質問方法を選びます。** Marmaladeのアカウントはありません。3つの方法は、1つのプロジェクトで併用できます。

   | | 回答するもの | 費用 |
   | - | - | - |
   | **お使いのコーディングエージェント**: Claude Code、Codex、Gemini CLI | エージェント自身のモデル。モデルが知っている範囲での回答 | お使いのプラン以外はかからず、キーは不要 |
   | **ご自身のルーターのキー**: OpenRouterまたは自前のルーター | APIで使える任意のモデル | ルーターの料金 |
   | **[Treg](https://treg.to)のキー** | 購入者が使うアプリ: ChatGPT、Gemini、Perplexity、Google AI ModeとAI Overviews、Copilot、Claude | 回答ごとの課金で、ほとんどは1セント未満 |

   コーディングエージェントの回答はChatGPTアプリの回答とは異なるため、レポートでは分けて表示します。アプリ本体に尋ねられるのはTregのキーだけです([各方法が測るもの](docs/own-key.md))。自分で無料で尋ねることもできます。`marmalade paste` は今週の質問をファイルに書き出します。それぞれをChatGPT、Gemini、Googleで尋ねて回答を貼り戻し、`marmalade paste --import FILE` を実行すると、スキャンの回答と同じように保存されます。
3. **設定して、最初の確認をします。** `marmalade start yoursite.com` は、まず手元で使えるものを調べます。Claude Code、Codex、Gemini CLIにサインイン済みでキーがなければ、そのエージェントの利用を提案します(`--engine claude_code`、`codex`、`gemini_cli` を指定すれば、確認なしでそのエージェントを使います)。Tregのキーがある場合はその入力を求め(入力内容は画面に表示されません)、プロジェクトの `.env` ファイルに保存します。あなたが承諾すると、トップページから競合と約25個の質問の案を作成します。続いて最初の確認を提案します。10個の質問をお使いのエージェントに尋ねるか、キーがあればChatGPT、Google AI Overviews、Perplexityに尋ねます(費用は約5セント)。費用がかかる各ステップの前に確認が入り、最後にレポートが開きます。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="Tregのキーがなく、マシンにClaude Codeがある状態で marmalade start を実行した例。Claude Codeの利用を提案し、それで競合5社と質問25個の案を作成し、ご自身のプランで10個の質問を尋ねます。Tregの費用はかかりません。そしてレポートを書き出します。CodexとGemini CLIも同じように動作します。">
  </picture>
</p>

4. **案を確認してから、すべてをスキャンします。** `start` はプロジェクトフォルダ `marmalade-yoursite-com` を作ります。その中の `marmalade.toml` を読んでください。ブランド、競合、質問を一覧にしたファイルです。競合の誤りは直し、購入者が尋ねそうにない質問は削除してください。そのうえで、次を実行します。

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` は最初に費用を表示し、marmalade.toml の `max_cost` で止まります。`marmalade schedule` はこれをタイマーに登録します。登録先は、cronの1行、macOSのlaunchdジョブ、Windowsのタスク、またはお使いのコンピュータの電源が切れていても動く[GitHub Actionsワークフロー](examples/scheduled-scan/marmalade.yml)です。`.env` にSlack、Discord、またはTeamsのwebhookを追加すると、実行のたびに主要な数値がそこに投稿されます([設定は2分](docs/slack.md))。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="5つのステップとそのコマンド。設定(init、doctor)、スキャン(scan)、確認(report、changes)、改善(plan、why、verify)、繰り返し(run、schedule、slack)。">
  </picture>
</p>

まだキーがない場合は、`marmalade demo --open` を試してください。架空のプロジェクトを作成し、そのレポートを開きます。プロジェクトフォルダで `marmalade` だけを実行すると、現在の状況と次に実行すべきコマンドが表示されます。[最初の10分](docs/quickstart.md)には、ソフトウェア会社、地域のビジネス、代理店、オープンソースプロジェクトのそれぞれに向けた最短の手順があります。最初の確認、プラン、ブリーフといった製品固有の用語は、[用語集](docs/glossary.md)で定義しています。

## 仕組み

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="質問は3つの方法のいずれかで尋ねます。すでにお持ちのコーディングエージェント(キー不要)、購入者が使うアプリ(ChatGPT、Gemini、Googleなど)向けのTregのキー、または任意のモデルをAPIで使えるご自身のルーターのキーです。すべての回答はお使いのマシンに保存されます。回答からレポート、プラン、エージェント用のMCPサーバーが得られます。">
  </picture>
</p>

Marmaladeは選んだ方法で各質問を尋ね、回答の全文をお使いのマシンに保存します。スコアからプランまで、それ以外の結果はすべて、保存した回答から導き出します。レポートには、各回答がどの方法で尋ねられたか(アプリ、API、コーディングエージェント)が表示されます。

TregまたはOpenRouterのキーがあれば、すべての回答を、TypeSafeの判定モデル[Jev](docs/judging.md)が1回ずつ採点します。費用は1回答あたり約$0.0001です。Jevは、回答が実際にどのブランドを指しているかを判定し、よくある単語や同名の別会社があなたの言及として数えられないようにします。さらに、各ブランドがどう説明されているか、どれが推奨されているか、あなたに関する事実が正しいかも採点します。返すのはラベルと確率だけで、Jev自身が文章を書くことはありません。モデルのバージョンは採点結果と一緒に保存されます([Jevへの質問の全文](docs/judging.md))。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start は1回の呼び出し(1セント未満)でサイトを読み、5つのトピックをそれぞれ5通りの言い方で下書きします。トピック agency crm を開いた例: ニッチを含む言い方、具体的なケース、best を使う言い方、チャット風の言い方、やり方を尋ねる質問。どの質問にも自社や競合の名前は入りません。">
  </picture>
</p>

## 得られるもの

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="デモデータでのmarmaladeのレポート。1文のまとめ、最初の3つのアクション、可視性、引用率、平均順位、推移グラフ、ランキング">
  </picture>
</p>

### 3つの数値

| 数値 | 意味 |
| - | - |
| 可視性 | 回答のうち、あなたの名前が挙がった回答の割合 |
| 引用率 | 回答のうち、あなたのサイトにリンクした回答の割合 |
| 平均順位 | あなたが挙がったとき、追跡対象のブランドの中での順位 |

可視性が40%なら、集計対象の回答100件のうち40件であなたの名前が挙がったという意味です。回答はスキャンのたびに変わるため、各数値にはノイズの幅が付いています。その幅より小さい変動には「ノイズの範囲内」と表示されます。あなたや競合の名前を含む質問も実行はされますが、スコアからは除外されます。そのため、数値はどのブランドにも挙がる可能性がある質問から出ます。各数値は、次のような回答から算出されます([詳しい算出方法](docs/scoring.md))。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="「best crm for a small agency」という質問への架空のAI回答。3つのブランドを挙げ、Lumenが2番目で、Lumen自身のサイトのリンクを引用し、トーンが採点されています。さらに、これが可視性、引用率、平均順位にどう加算されるかを示しています。">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="118件の回答での可視性43%には±9ポイントの幅があり、34%から52%です。次のスキャンと比べると、47%はノイズの範囲内、58%は実際の変化です。回答が増えると幅は狭まります: 25件で±19、118件で±9、300件で±6。">
  </picture>
</p>

### 誰が、どのように挙げられるか

- **ランキング。** 自分で選んだ競合と比較し、ブランドごとのシェア・オブ・ボイス、推移グラフ、そしてエンジン別、トピック別、質問別、購入者の段階別、質問者別、オーディエンス別の内訳が付きます。
- **最初のレポートから使える競合マップ。** 各トピックの回答がどの名前を挙げているかがわかります。まだ追跡していない名前も含まれます。`marmalade discover` でこれらの名前を一覧でき、`marmalade add-competitor` は保存済みの回答を読み直して競合を追加します。何も尋ね直す必要はありません。
- **AIがあなたをどう説明しているか。** 各エンジンがあなたについて書いた最新の文を並べて表示し、各言及のトーンも示します。あなたの名前が挙がった回答は `facts.md` と照らし合わせて確認され、誤った価格、誤ったプラン、別の製品の説明には印が付きます。
- **ニッチとそれ以外。** `niche` を設定する(またはMarmaladeに質問から見つけさせる)と、レポートは数値を、ニッチに触れる質問とそれ以外に分けます。
- **AIの回答がインストールするもの。** パッケージを公開している場合、`marmalade picks` は保存済みの回答がインストールまたはインポートしているパッケージを、コーディングエージェントを先頭にして一覧にします。自分のパッケージを marmalade.toml の `packages` に書くと、自分のものが選ばれなかったときに何が選ばれたかも表示します([使い方](docs/picks.md))。無料です。
- **回答そのもの。** レポートの任意の質問を開くと、各エンジンの回答を読めます。追跡対象のブランドには印が付き、引用されたページは種類別(自社サイト、競合サイト、レビューサイト、コミュニティ、ドキュメント)に分類されます。

### 何を直すか

`marmalade analyse` は、回答をもとにプランを作ります。プランは5種類のアクションを優先順位順に並べたものです。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="回答が示す5つのことが、それぞれ1種類のアクション(ページを書く、ページを直す、サイト設定、掲載を獲得する、スレッドに参加する)につながります。プランは関係する回答の割合で順位を付け、拒否されているAIボットが最初に来ます。">
  </picture>
</p>

各アクションには、裏付けとなる回答の数が示され、お使いのAIエージェントに渡せる指示が付いています。`marmalade next` は、今取り組む価値があることを示します。`marmalade brief ID` は、回答とエンジンが引用するページから、ページのブリーフを書きます。あなたの代わりに名前が挙がっているのは誰か、引用されているページにあってあなたのページにないものは何か、構成案、使ってよい事実が含まれます。ページは、お使いのエージェントかライターが下書きします。あるいは `marmalade draft ID` が、ブリーフと事実から最初の下書きを書きます。Treg経由か、お使いのマシンのコーディングエージェントのどちらかです。サイトにあなたを掲載してもらう、またはあなたについての記述を訂正してもらうアクションでは、`marmalade draft ID` は代わりに、送るためのメールを書きます。無料で、何も送信されません。下書きチェックの `marmalade check draft.md --for ID` は、誰が書いた下書きでもブリーフと照らし合わせ、事実ファイルにない数値を一覧にします。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="ループ。スキャンし、marmalade nextで判断し、ブリーフを作り、エージェントがページを書き、下書きをチェックし、次のスキャンで検証する。">
  </picture>
</p>

`marmalade why ID` は、その質問でエンジンが引用するページを読み、あなたのページとの違いを一覧にします。比較表、FAQ、価格、日付、構造化データなどです。示すのはそれらのページが何を持っているかであり、エンジンがなぜそれを選んだかではありません。ページを公開したら、`marmalade action ID --status shipped --url https://...` で印を付け、スキャンを続けてください。`marmalade verify` が、回答が動いたか、新しいページが引用されたかを教えます。ループ全体の手順: [docs/next-steps.md](docs/next-steps.md)。

### アラート、データ、その他の機能

- **アラート。** ある質問で3つのエンジンから名前が挙がらなくなった、誤った事実がある、エンジンが停止している、といった情報は、レポート、ダイジェスト、Slack・Discord・Teamsのメッセージの先頭に表示されます。`marmalade changes` は、前回のスキャン以降に動いたものを出力します。
- **保存済みの回答からさらに読み取れること。** レポートには、各ブランドへの言及がどれだけ好意的かの推移、あと一歩の質問(あなたのサイトが引用されているのに名前が挙がらない、または競合の名前が少しだけ多く挙がる質問)、各エンジンがサイトの種類別にどこから回答を得ているか、エンジンが頼る第三者のページとそこで誰と並んで名前が挙がるか、そして前回のスキャン以降に引用が減ったあなたのページと初めて引用された競合のページも表示されます。すべて手元の回答から読み取り、何も問い直しません。
- **llms.txtの下書き。** `marmalade llms-txt yoursite.com` は、AIエージェントが最初に読む主要ページの簡潔な索引を、サイトマップと各ページのタイトルと説明から書き出します。無料で、プロジェクトは不要です。あくまで下書きなので、公開前に目を通してください。
- **エンジンから見たあなた。** `marmalade identity yoursite.com` は、どの会社なのかがトップページから分かるかを確認します。構造化データ、ほかのプロフィールへのリンク、表記が統一された社名です。同じ名前を使っていて、エンジンが混同しかねないサイトを一覧にし、貼り付けるJSON-LDを下書きします。無料で、プロジェクトは不要です([詳細](docs/identity.md))。
- **Markdown版ページ。** `marmalade twins --from dist` は、各ページのプレーンなMarkdownコピーをその隣に書き出します(`/pricing` なら `/pricing.md`)。AIボットやエージェントが最も読み取りやすい形式です。公開中のサイトからも作成でき、Netlify、Cloudflare、Vercel、Next.js、nginx、GitHub Pages向けの設定を表示し、GPTBotが取得できることを確認します([詳細](docs/twins.md))。
- **回答するボットを通すrobots.txt。** `marmalade robots yoursite.com` は、質問に回答するボットがサイトを読めるようになる最小限の変更を加えて、robots.txtの下書きを作ります。ほかのクローラー向けに書いたルールはすべてそのまま残り、学習データを集めるだけのボットをブロックするかどうかはあなた次第です。無料で、プロジェクトは不要です。
- **修正をサイトのコードに入れる。** `marmalade fix yoursite.com --dry-run` は、サイトのリポジトリに何を書き込むかを表示します。robots.txt、llms.txt、llms-full.txt、IndexNowのキー、身元を示すJSON-LD、プルリクエストのチェックで、それぞれ、設定に置き場所を疑わせるものがない場合だけです。`--dry-run` を外すと、新しいgitブランチに書き込みます。コミットもプッシュもしません。`marmalade fix --undo` で直前の実行を取り消せます([使い方](docs/fix.md))。無料です。
- **サイトの見張り。** `marmalade watch yoursite.com` は無料の監査を実行し、前回の実行から何が変わったかを伝えます。新たに不合格になった項目や悪化した項目、再び合格した項目です。`--cron`、`--launchd`、`--windows`、`--github` は毎日のスケジュールを表示するか書き出し、アラートは設定したSlack、Discord、Teamsのwebhookに届きます([使い方](docs/watch.md))。
- **複数のサイトをまとめて。** `marmalade audit --batch sites.txt --csv scores.csv` は、ファイルにあるすべてのサイトを採点し、サイトごとに1行を書き出します。`marmalade indexnow` は、ページが新しくなった、または変更されたことを、BingとIndexNowを読むエンジンに知らせます([どちらも監査ガイドで説明しています](docs/audit.md))。
- **BingとGoogle自身が示す数値。** `marmalade webmaster` は、Bing Webmaster ToolsのAI Performanceレポートと、Search Consoleの生成AIレポートからダウンロードしたエクスポートを読みます。引用、AIが実行した検索、AIでの表示回数です。各ページは追跡中の回答と並べて表示され、追跡していないBingの検索には、質問として追加するコマンドが付きます([使い方](docs/webmaster.md))。
- **需要。** `marmalade volume` は、追跡中の各トピックとブランドについて、人々がAIツールにどのくらいの頻度で尋ねているかを約1セントで推定します。需要の大きいトピックほど、そのアクションがプランの上位に上がります。
- **サイトに来るAIボット。** `marmalade traffic access.log` は、お使いのサーバーログを読みます。どのAIボットがどのページを読んだか、どのページでエラーが出たか、AIの回答から何人が訪れたかがわかります。ログが手元にない場合は、Google Analytics 4、Plausible、Fathom、Matomo、Simple Analyticsの参照元のCSVを渡してください。無料で、ログの内容はどこにも送りません([ログの取得方法](docs/traffic.md))。
- **施策が効いた証拠。** `marmalade proof` は、公開した各ページについて、公開前と公開後のその質問の可視性と、当時と今の回答からの引用を一覧にします。レポートでは上部の近くに表示されます。AIがどこであなたの名前を挙げるかも、質問とエンジンのヒートマップで示します。
- **競合と、競合が勝っているサイト。** `marmalade rivals` は、各競合が押さえている質問と、それを勝ち取っているページを示します。`marmalade outreach` は、回答が引用する第三者のサイトと、そこであなたの名前が挙がる頻度、サイトごとの打ち手を一覧にします。
- **共有用カード。** `marmalade card` は、回答をもとに「AIが挙げる名前」の画像を描き、あなたのブランドをオレンジで示します。`--wins` は、前回は名前が挙がらず最新のスキャンで挙がった質問ごとに1枚作ります。`--animate` は、あなたのシェアがスキャンごとに動くグラフを作ります(ChromeとffmpegがあればMP4とGIF)。無料です。
- **README用バッジ。** `marmalade badge` は、AIの回答のうちどれだけがあなたを挙げたかを示すバッジを書き出し、定期スキャンがそれを最新に保ちます。`marmalade audit yoursite.com --badge` は、AI対応スコアを表示するバッジを出力します。どちらも無料です。
- **コーディングエージェントやルーターのモデルをエンジンに。** `engines` に `claude_code`、`codex`、`gemini_cli` を加えると、同じ質問がお使いのマシン上のそのエージェントにも送られるため、開発者向けツールはコーディングエージェントに推奨されているかを確認できます。`api:` とモデル名を加えると、ご自身のルーターのキーでそのモデルに質問が送られます。レポートでは、どちらもアプリの回答とは分けて表示します([設定方法](docs/own-key.md))。
- **クリックできるレポート。** `marmalade ui` はレポートを自分のコンピューター上のページとして開きます。アクションのステータス変更、質問や競合の追加、プランの更新、サイトチェックの実行がすべて無料でできます。スキャンとドラフトは料金表示つきでターミナルに残ります（[使い方](docs/ui.md)）。
- **データをファイルで。** `marmalade export` は、数値、プラン、保存済みのすべての回答をCSVで書き出します。`marmalade report --md` は、プルリクエストやwikiに使える短縮版をMarkdownで書き出します。
- **複数のクライアント。** [Agency Mode](#agency-mode)は、すべてのクライアントを1つのフォルダで運用します。使わない場合は、`marmalade overview` が各クライアントのプロジェクトフォルダを読み、全体をまとめた1ページを書き出します。
- **絞り込めるレポート。** 質問の表は、トピック、ペルソナ、エンジンで自分で絞り込めます。検索ボックスは、質問とその下の回答から語を探します。
- **あなたの言語のレポート。** ラベルと文章は、日本語、スペイン語、フランス語、ドイツ語、ポルトガル語、中国語でも用意されています。marmalade.tomlの `language`、または `[report] language` に従います。
- **1つのプロジェクトで複数の国。** 質問に独自の `country`(と `language`)を付けると、その国の購入者として質問されます。レポートは数値を国別に分け、質問の表は国で絞り込めます。同じ言葉でも国が違えば別の質問です。
- **お手持ちの質問。** `marmalade add-prompt --from export.csv` は、ほかのトラッカーやスプレッドシートから書き出した一覧を取り込みます。`marmalade suggest --from calls.txt` は、営業通話のメモやサポートチケットをエージェントに渡し、購入者が自分の言葉で尋ねる質問を抜き出させます。

## Agency Mode

クライアント向けのAI検索支援を、1つのフォルダで運営できます。このページ冒頭の代理店向けの行をコーディングエージェントに貼り付けるか、自分で `marmalade agency setup` を実行してください。代理店の名前、連絡先、ブランドカラー、ロゴと、最初のクライアントを尋ね、クライアントの設定案を作り、最初のスキャンを提案してHQを開きます。`marmalade agency init` は、ワークスペースだけを作ります。`agency add` は、各クライアントをそのトップページから登録します(1サイトずつ、または顧客一覧のCSVから)。`agency pitch prospect.com` は、営業通話用の1ページの現状まとめを作ります。AIがその会社の名前を挙げる頻度、代わりに挙がる名前、状況を変える3つの作業が載ります。`agency run` は、設定した月間およびクライアントごとの支出上限の範囲で、稼働中の全クライアントをスキャンします。費用がかかる前に確認が入ります。クライアント向けレポートには、あなたのロゴ、色、連絡先が入り、PDFに印刷できます。`whitelabel = true` を設定すると「Made with Marmalade」の行も消えます。`agency schedule` は、毎週月曜に上限の範囲で全クライアントを実行し、HQの要約をSlack、Discord、Teamsに投稿します。`agency monthly` は各クライアントの2ページの月次レポートを、`agency portal` はクライアントごとのページ(一覧に載らないリンク)を書き出します。`agency deck` は提案内容を6枚のスライドにします。`agency prospects "dentist" --city Austin` は、ある業種でAIの回答から漏れている事業者を一覧にします。これが営業先の候補になります。ターミナルを使わない場合は、[代理店向けテンプレート](https://github.com/AlexjComeau/marmalade-agency-template)を使うと、すべてがGitHubのマシン上で動きます。設定はブラウザから行います。

`agency hq` は、月曜の朝に見る代理店のダッシュボード、HQを書き出します。全クライアントの可視性の推移、各クライアントと最大の競合との比較、対応が必要なクライアント(緊急のものから順に)とその理由になったルール(実際の低下、誤った事実、古いスキャン、公開した作業がない、成果が伸びないまま近づく更新日)、全エンジンのカバー状況、契約更新、予算、ポートフォリオ全体の傾向が並びます。作業ボードでは、全クライアントの作業を段階ごとに、担当者ごとの負荷とともに確認できます。`marmalade agency demo --open` は、8社のクライアントを持つ架空の代理店を無料で作成します。詳しくは[ガイド](docs/agencies.md)をご覧ください。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/agency-hq-dark.png">
    <img src="docs/agency-hq-light.png" width="900" alt="デモ代理店のHQ。主要な数値、全クライアントの可視性の推移、各クライアントと最大の競合の比較、対応が必要なクライアント">
  </picture>
</p>

## エージェントから使う

`marmalade init` は、プロジェクトの設定と同時にAIエージェントも接続します。Claude Code、Cursor、VS Codeがフォルダを開くときに読むMCP設定(MCPは、エージェントがツールを呼び出すための標準的な方法です)と、どのコマンドに費用がかかるかをあらゆるエージェントに伝える `AGENTS.md` を書き出します。既存のプロジェクトには `marmalade connect` で同じことができます。`marmalade connect --client NAME` は、Codex、Gemini CLI、Zedなど、ほかのエージェント向けの設定を書き出します([docs/install.md](docs/install.md))。エージェントが必要とするすべてのコマンドは、`--json` を付けるとJSONを出力します。サーバーは、プラグインの定型手順をMCPプロンプトとして、レポート、プラン、事実ファイルをリソースとしても提供します。`marmalade schema` は、全コマンドをエージェント向けに1つのJSONドキュメントで説明します。ほかのMCPクライアントでは、サーバーを自分で追加してください。

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

このサーバーは公式の [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) に `io.github.AlexjComeau/marmalade` として、また [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade) にも掲載されています。

プラグインは、同じツールに加えて、7つのコマンドを追加します。`/marmalade:setup`、`/marmalade:site-check`(サイトの無料チェック)、`/marmalade:report`、`/marmalade:next-action`、`/marmalade:build-page`、そして代理店向けの `/marmalade:monday` と `/marmalade:pitch` です。どれも、先にMarmaladeをインストールしておく必要があります。

| エージェント | インストール |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`、その後 `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`、その後 `/plugins` からMarmaladeをインストール |
| Cursor | [plugin](plugin/)フォルダを `~/.cursor/plugins/local/marmalade` にコピーし、Developer: Reload Windowを実行します。下のボタンはMCPサーバーだけを追加します。 |
| その他のエージェント | `npx skills add AlexjComeau/marmalade` で下の7つのスキルをインストールします(Node.js 22.20以降が必要です) |
| どのエージェントでも(MCPサーバーのみ) | `marmalade connect --list` で対応するエージェントを確認し、プロジェクトで `marmalade connect --client NAME` を実行します |
| インストールリンク | [VS Code、Kiro、Cursor、LM Studio、Goose](docs/install.md#install-links): リンクでMCPサーバーを追加し、そのあとプロジェクトのフォルダを指定します |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="MarmaladeのMCPサーバーをCursorに追加" height="32"></a>

### エージェント向けスキル

| スキル | エージェントができること |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | 追跡を設定し、最初のスキャンの費用を見積もり、あなたの承諾を得て実行し、レポートを読む |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | AIボットがサイトを読み取れるかを確認し、妨げているものを直す。無料 |
| [ai-identity-check](plugin/skills/ai-identity-check/SKILL.md) | どの会社なのかがトップページから分かるかを確認し、JSON-LDを下書きする。無料 |
| [ai-markdown-twins](plugin/skills/ai-markdown-twins/SKILL.md) | AIボット向けの各ページのMarkdownコピーを確認、または作成する。無料 |
| [ai-webmaster-reports](plugin/skills/ai-webmaster-reports/SKILL.md) | ダウンロードしたエクスポートから、BingとGoogle自身のAI関連の数値を読む。無料 |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | ログから、どのAIボットが訪れ、AIの回答から誰が来たかを読む。無料 |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | 取りこぼしている質問を、ブリーフ、ページ、チェック済みの下書きに変える |

Node.js 22がない場合は、[plugin/skills](plugin/skills/)のフォルダを、エージェントのスキルフォルダにコピーしてください。たとえばClaude Codeなら、プロジェクトの `.claude/skills/` です。

これらのツールは、プロジェクトの設定、保存済みの回答の読み取り、プランに沿った作業、ブリーフの作成、下書きのチェックを行います。サイト監査の実行、競合サイトとの比較、前回の `marmalade watch` からの変化の確認、`marmalade fix` が書き込む内容の表示(書き込みはしません)もできます。サイトのチェックは、プロジェクトのないフォルダでも実行できます。ターミナルを持たないエージェントのためには、`start_project` がプロジェクトを作成します。`/marmalade:build-page` はページを書き、あなたが指示したときだけプルリクエストにします。応答はモデルが扱いやすい大きさに収められ、長い一覧は1ページずつ返されます。お金を使うMCPツールはありません。費用がかかるコマンドは、有料と明示されてエージェントに届きます。エージェントは、費用をあなたに伝え、あなたが承諾したあとにだけ実行します。`get_report` はレポートの数値と、書き出したレポートページのパスをエージェントに返すので、エージェントはレポートの場所をあなたに伝えるか、代わりに開くことができます。ほかのクライアントの設定方法と、ツールの全一覧: [docs/agent.md](docs/agent.md)。

## 費用

コーディングエージェントは、お使いのプラン以外に費用がかかりません。購入者が使うアプリの場合、支払うのはTregの呼び出し料金だけです。次は、設定チェック(`marmalade doctor`)と `--dry-run` が使う、1回答あたりの見積もりです。

| エンジン | 1回答あたり |
| - | - |
| Google AI Mode、Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

50個の質問を最初の6つのエンジンに尋ねると回答は300件になり、費用は1回のスキャンで約$1.12です。毎週なら月約$4.80、毎日なら月約$34です。Claudeは初期設定ではオフです。Claudeの1回答の費用が、ほかの6つのエンジンの合計より高いためです。Tregは各呼び出しの実際の費用を報告し、Marmaladeはそれを回答ごとに保存します。`marmalade.toml` の `max_cost` で、1回のスキャンの上限を設定します。見積もりが上限に収まる場合にだけ、呼び出しが開始されます。2026年11月26日の実際の呼び出しから測定した価格と、各エンジンのTregツールは、[docs/engines.md](docs/engines.md)にあります。

お金がかかる可能性のあるコマンドは5つあります。どれも、何かを呼び出す前に、費用と、誰が請求するかを表示します。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan、run、volume、init --site、draftは費用がかかる場合があり、先に費用と請求元を表示します。コーディングエージェントにTregの費用はかかりません。お使いのプランで動くためです。それ以外のコマンドとすべてのMCPツールは無料で、max_costがすべてのスキャンに上限を設けます。">
  </picture>
</p>

Claudeは、有料トラッカーが最も高く課金するエンジンです。Jamはこれをアドオンとして販売しています。2026年11月26日にJamの計算ツールが表示したどの規模でも、7エンジンすべてを含むMarmaladeの請求額が、そのアドオン単体の料金を下回りました。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="すべての質問を7つのエンジンに1日おきに尋ねた場合の月額費用。50個の質問: Jam $282、Marmalade $66。200個の質問: Jam $591、Marmalade $262。400個の質問: Jam $1,003、Marmalade $525。いずれの場合も、Marmaladeの請求額全体が、JamのClaudeアドオン単体より低くなります。">
  </picture>
</p>

## ホスト型トラッカーとの比較

Jam、Peec AI、OtterlyAI、Profoundが各社のサイトに掲載している内容(2026年11月26日に確認)と、Marmaladeの内容を比べます。全プランと全機能を製品名つきで比較した表は、[docs/compare.md](docs/compare.md)にあります。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="同じ追跡の月額：Jam Starting out は$144、Marmaladeなら約$4.80。Peec AI Starter は$95、約$7.40。OtterlyAI Standard は189ユーロ、約$26。価格は2026年11月26日時点。">
  </picture>
</p>

| | Marmalade | ホスト型トラッカー |
| - | - | - |
| 価格 | API呼び出し料金のみ。50個の質問を6つのエンジンに毎週尋ねて月約$4.80 | サブスクリプション。掲載されているプランで月€29から$974、または見積もり |
| データ | すべての回答を完全な形で、お使いのマシン上のSQLiteファイル1つに保存 | 各社のクラウド上 |
| Claude | 原価で、1回答あたり約6.5セント | アドオン、クレジット3倍消費、またはEnterpriseのみ |
| サイトに来るAIボット | お使いのサーバーログから、無料 | Peec AI、OtterlyAI、Profoundに含まれる |
| トピックの需要 | AI検索ボリューム、1回の更新で約1セント | Peec AIとProfoundに含まれる |
| ページ制作 | ブリーフ、求めれば最初の下書き、下書きチェック、エージェントがプルリクエストを作成 | JamとProfoundがページの下書きを作成 |
| エージェント | MCPサーバー、7つのエージェントスキル、Claude Code・Codex・Cursorのプラグイン、`--json` 出力、AGENTS.md | 4社すべてがMCPに対応 |
| チームログイン、AIショッピング | 未対応 | ログインは4社すべて、ショッピングはPeec AIとProfound |
| ソース | オープンソース、MIT | クローズド |

## ほかのオープンソースのツール

AIがあなたについて何と言っているかを無料で確かめる方法は、Marmaladeだけではありません。

自分でホストできるトラッカーが、ほかに3つあります。

- **[Elmo](https://github.com/elmohq/elmo)**(MIT): 各質問を1日に何度も投げ、回答をPostgreSQLに保存するウェブアプリ。スクレイピングサービスがChatGPT、Gemini、Googleの各アプリを読みます。
- **[Limelit Open](https://github.com/limelit-co/open)**(Apache-2.0): ダッシュボード、MCPサーバー、SQLiteファイルを備えた単一のプログラム。APIキー1つで始められ、スクレイパーがCopilotとGoogleのAI回答を加えます。
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)**(MIT): ChatGPT、Gemini、Google AI Mode、Perplexityに対応したダッシュボード、コマンドライン、MCPサーバー。回答はBright Data経由で集め、結果は既定でブラウザ内に残ります。

そのほかのトラッカーと、サイト側の無料ツールは[docs/alternatives.md](docs/alternatives.md)にあります。

## 作った理由

私はGTM(go-to-market)エンジニアです。何か月も前から毎週、主要なAIエンジンすべて(ChatGPT、Claude、Gemini、Perplexity、Copilot、GoogleのAI)に購入者が尋ねそうな質問を投げかけ、どのブランドが挙げられるか、どのページが引用されるか、AI検索からの流入がどこから来ているかを確かめてきました。毎回何かしらの学びがあり、質問を練り直し、言及と数える基準を厳しくし、直す順番を明確にするという形で、方法を改善し続けてきました。

同じ数か月の間に、これをサービスとして売る会社が増えました。私の考えでは、そのほとんどは若い会社には手の届かない価格です。しかし、その裏にある作業はAPI呼び出しの集まりで、小規模な構成なら月数ドルで済みます。上の表のとおりです。そこで、まさにその費用だけで使えるMarmaladeを作りました。お使いのマシンで動作し、すべての回答を開けるファイルに保存し、回答を修正すべき点の短い優先順位付きリストに変えます。高価なAEOサービスには予算を出せなくても、この仕事をきちんとやりたいチームのために作りました。無料のオープンソースで、支払うのはAPI呼び出しの料金だけです。

あなたもグロースの仕組みを作っているなら、何を追跡しているかぜひ聞かせてください。連絡先は[GitHub](https://github.com/AlexjComeau)です。

## お使いのマシンから外部に送られるもの

Marmaladeには、独自のサーバーもアカウントもテレメトリーもありません。質問の送り先は、どう尋ねるかによって変わります。

- お使いのマシン上のコーディングエージェントは、質問をその開発元(Anthropic、OpenAI、Google)に送ります。そのエージェントでのご自身のアカウントで行われ、Marmaladeのキーは一緒に送られません。
- Tregのキーを使う場合、質問、国、言語はTregに送られ、Tregが各エンジンに渡します。
- 採点では、質問、回答、ブランド名、事実ファイルがTreg経由でJevに送られます。
- `init --site` はトップページを読みます。`volume` はトピックとブランド名を送ります。Slack、Discord、Teamsにメッセージが届くのは、webhookを設定した場合だけです。
- `draft` は、ページのブリーフと事実ファイルをTreg経由でClaudeに、またはお使いのマシンのコーディングエージェントに送ります。実行したときだけです。
- `api:MODEL` として指定したエンジンには、ご自身のルーター経由で、ご自身のキーを使って尋ねます。その質問はルーターに送られ、Tregには送られません([詳細](docs/own-key.md))。

それ以外はすべて、お使いのマシンに残ります。完全な一覧は[SECURITY.md](SECURITY.md)にあります。[PRIVACY.md](PRIVACY.md)はプライバシーに関する説明です。何がお使いのマシンから出るか、何がどこに保存されるかを記しています。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="質問は3つの方法のいずれかで尋ねられます。コーディングエージェント経由でご自身のアカウントのまま開発元へ、Treg経由で購入者が使うアプリへ、またはご自身のルーター経由です。回答はローカルのデータベースに戻ります。採点、ボリューム、init --siteはもう少し多くのデータを送ります。Slack、公開Webページ、サーバーログは任意です。Marmaladeのサーバー、アカウント、テレメトリーはありません。">
  </picture>
</p>

アプリ自体の回答に使うTregについて詳しくは、次を参照してください。

- [treg.to/pricing](https://treg.to/pricing) - 各呼び出しの費用
- [treg.to/docs](https://treg.to/docs) - キーと呼び出しの仕組み
- [treg.to/mcp/](https://treg.to/mcp/) - この9つだけでなく、すべてのTregツールをエージェント内で利用
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - これらのツールを使ったGTM業務のTreg公式ガイド

## FAQ

**有料のAI可視性トラッカーに、無料で使えるオープンソースの代替ツールはありますか。** はい。MarmaladeはMITライセンスで、サブスクリプションなしでお使いのマシンで動作します。支払うのはAPI呼び出しの料金だけです。ほかのオープンソースのツールは[docs/alternatives.md](docs/alternatives.md)にあります。

**AI検索でのブランドの可視性を追跡するには、いくらかかりますか。** Marmaladeなら、お使いのコーディングエージェント経由の場合、そのプラン以外の費用はかかりません。購入者が使うアプリの場合は、50個の質問を6つのエンジンに尋ねて1回のスキャンあたり約$1.12、毎週なら月約$4.80、毎日なら約$34です。サブスクリプションはなく、費用はAPI呼び出し分だけで、各スキャンの金額は実行前に表示されます。

**ChatGPTが当社の代わりに勧めている競合はどこですか。** Marmaladeのレポートは、質問ごとに、各エンジンが挙げたブランドを示します。`marmalade discover` は、エンジンが繰り返し挙げるのにまだ追跡していない名前を一覧にし、`marmalade why ID` は、エンジンが引用するページにあってあなたのページにないものを示します。

**規模が大きい場合、費用の差はどうなりますか。** 規模が大きくなると差は縮まります。1日に1,000個の質問を尋ねる規模では、API料金は決して小さくありません。全プラン、算出方法、そして有料トラッカーの価格で得られてMarmaladeにできないことは、[docs/compare.md](docs/compare.md)にあります。

**AIの回答が毎回変わるのに、数値は信頼できますか。** ノイズの幅と合わせて読んでください。すべての可視性の数値には幅が付いていて、その範囲内の変動は偶然です。

Windowsを含む、そのほかの質問: [docs/faq.md](docs/faq.md)。問題が起きたとき: [docs/troubleshooting.md](docs/troubleshooting.md)。

## ドキュメント

| はじめに | 本番で使う | リファレンス |
| - | - | - |
| [最初の10分](docs/quickstart.md) | [毎日のレポートをSlack、Discord、Teamsで](docs/slack.md)、[Agency Mode](docs/agencies.md) | [すべてのコマンド](docs/commands.md)、[タブ補完](docs/completion.md)、[バージョンに合ったガイド](docs/docs-command.md) |
| [回答からページへ](docs/next-steps.md) | [スケジュール実行](docs/schedule.md)、[プルリクエストのゲート](docs/gate.md)、[毎日の見張り](docs/watch.md) | [すべての設定キー](docs/configuration.md) |
| [FAQ](docs/faq.md)と[用語集](docs/glossary.md) | [エージェントから使う](docs/agent.md)、[エージェントに追加する](docs/install.md)、[Museから使う](docs/muse.md) | [数値の算出方法](docs/scoring.md)、[ベンチマーク](docs/benchmark.md) |
| [トラブルシューティング](docs/troubleshooting.md) | [有料トラッカーの費用](docs/compare.md)、[ほかのオープンソースのツール](docs/alternatives.md) | [エンジンと費用](docs/engines.md)、[内部構成](docs/architecture.md)、[AIが選ぶパッケージ](docs/picks.md) |
| [実際のレポート例](examples/live-report/)、[AIが挙げる名前](examples/who-gets-named/) | [サイトに来るAI](docs/traffic.md)、[効果はあったか](docs/impact.md)、[クリックできるレポート](docs/ui.md)、[コードに入れる修正](docs/fix.md) | [AIエージェント向けの手順書](AGENTS.md) |
| [質問パックなどの拡張を追加する](CONTRIBUTING.md) | [サイト監査とAI対応スコア](docs/audit.md)、[エンジンから見たあなた](docs/identity.md)、[Markdown版ページ](docs/twins.md) | [BingとGoogleのAI関連の数値](docs/webmaster.md) |

## Marmaladeが担う範囲

Marmaladeが提供するのは、プラン、ブリーフ、エージェント向けの指示、求めたときの最初の下書き、下書きチェックです。ページを仕上げるのは、あなた、ライター、またはお使いのエージェントです。エージェントがプルリクエストを開くのは、あなたが指示したときだけです。レポートは開いて読むファイルで、スケジュール実行はcron、launchd、Windowsのタスクスケジューラ、またはGitHub Actionで行います。`marmalade fix` はサイトのリポジトリにファイルを書き込むところで止まります。コミットもプッシュもデプロイもしません。

## プロジェクト内のファイル

`marmalade.toml` には、ブランド、競合、エンジン、質問を記録します。各質問は `[[prompt]]` エントリです。`facts.md` には、あなたの製品について正しい内容を記録します。これにより、誤った回答を見つけられます。`marmalade.db` には、尋ねたこととその回答のすべてが入っていて、`marmalade export` でCSVとして書き出せます。追加したキー(Tregのものも、ルーターのものも)は `.env` に保存されます。

[クイックスタート](docs/quickstart.md) - [トラブルシューティング](docs/troubleshooting.md) - [変更履歴](CHANGELOG.md) - [コントリビューション](CONTRIBUTING.md) - [セキュリティ](SECURITY.md) - [プライバシー](PRIVACY.md) - MITライセンス。
