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
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Glama の Marmalade"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/">デモレポート</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">ドキュメント</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">比較</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">変更履歴</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">ディスカッション</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## AEO / GEO に何百ドルも払うのは、もうやめましょう。

**Marmaladeは、購入者が尋ねる質問をChatGPT、Gemini、Perplexityなど7つのAIエンジンに投げかけ、どのブランドが推奨されるかを示します。** そのうえで、あなたの名前も挙がるようにするために、書くべきページや直すべきページを優先順位付きのプランにまとめます。キーなしで、すでにお使いのコーディングエージェント(Claude Code、Codex、Gemini CLI)から始められます。アプリ自体の回答が欲しくなったら、キーを追加してください。

Claude Code でのセットアップを最初から最後まで（1:37）：

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

AEO（アンサーエンジン最適化）において、Profound、Peec AI、Jamのオープンソース代替です。お使いのマシンで動作し、すべての回答を保存します。コーディングエージェント経由の最初の確認は、すでにお使いのプラン以外に費用がかかりません。購入者が使うアプリをトラッキングする場合に支払うのはAPI呼び出しの料金だけで、50個の質問を6つのエンジンで毎週実行した場合、月約**$4.80**です。Jamのエントリープランでは、同じ内容のトラッキングが月$144です([全プランの比較](docs/compare.md))。

TregまたはOpenRouterのキーがあれば、すべての回答を、TypeSafeの判定モデル[Jev](docs/judging.md)が採点します。費用は1回答あたり約$0.0001です。Jevは、回答が実際にどのブランドを指しているかを判定し、よくある単語や同名の別会社をあなたの言及として数えないようにします。さらに、各ブランドをどう紹介しているか、どれを勧めているか、あなたの事実を正しく述べているかも採点します。Jevはラベルと確率だけを返し、自分で文章を書くことはありません。

<p align="center">
  <img src="docs/demo.gif" width="800" alt="1つのコマンドでサンプルプロジェクトを作成し、レポートが開きます。スコア、推移グラフ、リーダーボードが表示されます">
</p>

インストールする前に確認できます。[デモレポート](https://alexjcomeau.github.io/marmalade/)と、PostHogの[実際のレポート](https://alexjcomeau.github.io/marmalade/posthog/)([関連ファイル](examples/live-report/))です。PostHogのレポートは、5つのエンジンからの118件の回答をもとにしていて、費用は20セントでした。プロダクト分析、CRM、メールマーケティングについて、[AIが挙げる名前](examples/who-gets-named/)を示すカードもあります。

## はじめに

**エージェントに任せましょう。** Claude Code、Codex、Cursor などのコーディングエージェントに1行を貼り付けます:

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

AI検索の仕事を請け負う代理店の方は:

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

エージェントがMarmaladeをインストールし、いくつか質問をしてからレポートを開きます。代理店なら、最初のクライアントが入ったHQを開きます。アカウントもカードもキーも、始めるのに要りません。手順は[AGENTS.md](AGENTS.md)にあります。

ターミナルを使わない場合は、[テンプレート](https://github.com/AlexjComeau/marmalade-template)で GitHub のマシン上で毎週 Marmalade を実行できます。設定はブラウザだけで完了します。

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

pipxは初めてですか。[先にインストールしてください](https://pipx.pypa.io)。uv を使う場合は `uv tool install marmalade-ai` です。アップグレードは `pipx upgrade marmalade-ai`、削除は `pipx uninstall marmalade-ai` です。Windowsに関する注意点は[FAQ](docs/faq.md)にあります。

1. **サイトを無料でチェックします。** `marmalade audit yoursite.com` を実行すると、AIボットがサイトを読み取れるかどうかがわかります。キーもプロジェクトも不要です。
2. **Marmaladeの質問方法を選びます。** Marmaladeのアカウントはありません。3つの方法は、1つのプロジェクトで併用できます。

   | | 回答するもの | 費用 |
   | - | - | - |
   | **お使いのコーディングエージェント**: Claude Code、Codex、Gemini CLI | エージェント自身のモデル。モデルが知っている範囲での回答 | お使いのプラン以外はかからず、キーは不要 |
   | **[Treg](https://treg.to)のキー** | 購入者が使うアプリ: ChatGPT、Gemini、Perplexity、Google AI ModeとAI Overviews、Copilot、Claude | 回答ごとの課金で、ほとんどは1セント未満 |
   | **ご自身のルーターのキー**: OpenRouterなど | APIで使える任意のモデル | ルーターの料金 |

   コーディングエージェントの回答はChatGPTアプリの回答とは異なるため、レポートでは分けて表示します。アプリそのものに届くのはTregのキーだけです([各方法が測るもの](docs/own-key.md))。
3. **設定して、最初の確認をします。** `marmalade start yoursite.com` は、お持ちのものを調べます。Claude Code、Codex、Gemini CLIにサインイン済みでキーがなければ、そのエージェントの利用を提案します(`--engine claude_code`、`codex`、`gemini_cli` で指定することもできます)。Tregのキーがあれば、入力を表示せずにキーを尋ね、プロジェクトの `.env` ファイルに保存します。確認に同意すると、トップページから競合と約25個の質問の案を作成します。続いて最初の確認を提案します。お使いのエージェントで10個の質問を実行するか、キーがあればChatGPT、Google AI Overviews、Perplexityで10個の質問を実行し、費用は約5セントです。費用がかかる各ステップの前に確認が入り、最後にレポートが開きます。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="Tregのキーがなく、マシンにClaude Codeがある状態で marmalade start を実行した例。Claude Codeの利用を提案し、それで競合5社と質問25個の案を作成し、ご自身のプランで10個の質問を実行します。Tregの費用はかかりません。そしてレポートを書き出します。CodexとGemini CLIも同じように動作します。">
  </picture>
</p>

4. **案を確認してから、すべてをスキャンします。** `start` はプロジェクトフォルダ `marmalade-yoursite-com` を作ります。その中の `marmalade.toml` を読んでください。ブランド、競合、質問を一覧にしたファイルです。競合の誤りは直し、購入者が尋ねそうにない質問は削除してください。そのうえで、次を実行します。

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` は最初に費用を表示し、marmalade.toml の `max_cost` で止まります。`marmalade schedule` はこれをタイマーに登録します。cronの1行、macOSのlaunchdジョブ、Windowsのタスクスケジューラ、またはお使いのマシンの電源が切れていても動く[GitHub Actionsワークフロー](examples/scheduled-scan/marmalade.yml)から選べます。`.env` にSlack、Discord、またはTeamsのwebhookを追加すると、実行のたびに主要な数値がそこに投稿されます([設定は2分](docs/slack.md))。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="5つのステップとそのコマンド。設定(init、doctor)、スキャン(scan)、確認(report、changes)、改善(plan、why、verify)、繰り返し(run、schedule、slack)。">
  </picture>
</p>

まだキーがありませんか。`marmalade demo --open` を実行すると、架空のプロジェクトを作成し、そのレポートを開きます。プロジェクトフォルダで `marmalade` だけを実行すると、現在の状況と次に実行すべきコマンドが表示されます。[最初の10分](docs/quickstart.md)では、手動で行う方法も含めて、すべてのステップを順に説明しています。最初の確認、プラン、ブリーフといった製品固有の用語は、[用語集](docs/glossary.md)で定義しています。

## 仕組み

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="質問は3つの方法のいずれかで投げられます。すでにお持ちのコーディングエージェント(キー不要)、購入者が使うアプリ(ChatGPT、Gemini、Googleなど)向けのTregのキー、または任意のモデルをAPIで使えるご自身のルーターのキーです。すべての回答はお使いのマシンに保存されます。回答からレポート、プラン、エージェント用のMCPサーバーが得られます。">
  </picture>
</p>

Marmaladeは選んだ方法で各質問を投げ、完全な回答をお使いのマシンに保存します。スコアからプランまで、それ以外の結果はすべて、保存した回答から導き出します。レポートには、各回答がどの方法で尋ねられたか(App、API、Coding agent)が示されます。TregまたはOpenRouterのキーがあれば、各回答はJevが1回だけ採点します。モデルのバージョンは採点結果と一緒に保存されます([Jevに何を尋ねているか(原文のまま)](docs/judging.md))。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start は1回の呼び出し（1セント未満）でサイトを読み、5つのトピックをそれぞれ5通りの言い方で下書きします。トピック agency crm を開いた例：ニッチを含む言い方、具体的なケース、best を使う言い方、チャット風の言い方、やり方を尋ねる質問。どの質問にも自社や競合の名前は入りません。">
  </picture>
</p>

## できること

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="デモデータでのmarmaladeのレポート。1文のまとめ、最初の3つのアクション、可視性、引用シェア、平均順位、推移グラフ、リーダーボード">
  </picture>
</p>

### 3つの数値

| 数値 | 意味 |
| - | - |
| 可視性 | 回答のうち、あなたの名前が挙がった回答の割合 |
| 引用シェア | 回答のうち、あなたのサイトにリンクした回答の割合 |
| 平均順位 | あなたが挙がったとき、トラッキング対象のブランドの中での順位 |

可視性が40%なら、集計対象の回答100件のうち40件であなたの名前が挙がったという意味です。回答はスキャンのたびに変わるため、各数値にはばらつきの幅が付いています。その幅より小さい変動には「ばらつきの範囲内」と表示されます。あなたや競合の名前を含む質問も実行はされますが、スコアからは除外されます。そのため、どのブランドが挙がってもおかしくない質問だけから数値が出ます。各数値は、次のような回答から算出されます([詳しい算出方法](docs/scoring.md))。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="「best crm for a small agency」という質問への架空のAI回答。3つのブランドを挙げ、Lumenが2番目で、Lumen自身のサイトのリンクを引用し、トーンが採点されています。さらに、これが可視性、引用シェア、平均順位にどう加算されるかを示しています。">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="118件の回答での可視性43%には±9ポイントの幅があり、34%から52%です。次のスキャンと比べると、47%はノイズの範囲内、58%は本当の変化です。回答が増えると幅は狭まります：25件で±19、118件で±9、300件で±6。">
  </picture>
</p>

### 誰が、どのように挙げられるか

- **リーダーボード。** 選んだ競合との比較に、ブランドごとのシェア・オブ・ボイス、推移グラフ、そしてエンジン別、トピック別、質問別、購入者の段階別、質問者別、オーディエンス別の内訳が付きます。
- **最初のレポートから競合マップ。** 各トピックの回答がどの名前を挙げているかがわかります。まだトラッキングしていない名前も含まれます。`marmalade discover` でこれらの名前を一覧でき、`marmalade add-competitor` は保存済みの回答を読み直して競合を追加します。何も尋ね直す必要はありません。
- **AIがあなたをどう説明しているか。** 各エンジンがあなたについて書いた最新の文を並べて表示し、各言及のトーンも示します。あなたの名前が挙がった回答は `facts.md` と照らし合わせて確認され、誤った価格、誤ったプラン、別の製品の説明には印が付きます。
- **ニッチとそれ以外。** `niche` を設定する(またはMarmaladeに質問から見つけさせる)と、レポートは数値を、ニッチに触れる質問とそれ以外に分けます。
- **回答そのもの。** レポートの任意の質問を開くと、各エンジンの回答を読めます。トラッキング対象のブランドには印が付き、引用されたページは種類別(自社サイト、競合サイト、レビューサイト、コミュニティ、ドキュメント)に分類されます。

### 何を直すか

`marmalade analyse` は、回答を5種類の優先順位付きアクションからなるプランに変えます。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="回答が示す5つのことが、それぞれ1種類のアクション（ページを書く、ページを直す、サイト設定、掲載を獲得する、スレッドに参加する）につながります。プランは関係する回答の割合で順位を付け、拒否されているAIボットが最初に来ます。">
  </picture>
</p>

各アクションには、裏付けとなる回答の数が示され、お使いのAIエージェントに渡せる指示が付いています。`marmalade next` は、今やる価値があることを教えます。`marmalade brief ID` は、回答とエンジンが引用するページから、ページのブリーフを書きます。あなたの代わりに名前が挙がっているのは誰か、引用されているページにあってあなたのページにないものは何か、構成案、使ってよい事実が含まれます。ページは、お使いのエージェントかライターが下書きします。あるいは `marmalade draft ID` が、ブリーフと事実から最初の下書きを書きます。Treg経由か、お使いのマシンのコーディングエージェントのどちらかです。下書きチェックの `marmalade check draft.md --for ID` は、どの下書きもブリーフと照らし合わせ、事実ファイルにない数値を一覧にします。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="ループ。スキャンし、marmalade nextで判断し、ブリーフを作り、エージェントがページを書き、下書きをチェックし、次のスキャンで検証する。">
  </picture>
</p>

`marmalade why ID` は、その質問でエンジンが引用するページを読み、あなたのページとの違いを一覧にします。比較表、FAQ、価格、日付、構造化データなどです。示すのはそれらのページが何を持っているかであり、エンジンがなぜそれを選んだかではありません。ページを公開したら、`marmalade action ID --status shipped --url https://...` で印を付け、スキャンを続けてください。`marmalade verify` が、回答が動いたか、新しいページが引用されたかを教えます。ループ全体の手順: [docs/next-steps.md](docs/next-steps.md)。

### アラート、データ、その他の機能

- **アラート。** 3つのエンジンで質問を失った、誤った事実がある、エンジンが停止している、といった情報は、レポート、ダイジェスト、Slack・Discord・Teamsのメッセージの先頭に表示されます。`marmalade changes` は、前回のスキャン以降に動いたものを出力します。
- **保存済みの回答からさらに読み取れること。** レポートには、各ブランドへの言及がどれだけ好意的かの推移、あと一歩の質問(あなたのサイトが引用されているのに名前が挙がらない、または競合の名前が少しだけ多く挙がる質問)、各エンジンがサイトの種類別にどこから回答を得ているか、エンジンが頼る第三者のページとそこで誰と並んで名前が挙がるか、そして前回のスキャン以降に引用が減ったあなたのページと初めて引用された競合のページも表示されます。すべて手元の回答から読み取り、何も問い直しません。
- **llms.txtの下書き。** `marmalade llms-txt yoursite.com` は、AIエージェントが最初に読む主要ページの簡潔な索引を、サイトマップと各ページのタイトルと説明から書き出します。無料でプロジェクト不要、公開前に読んで直すための下書きです。
- **需要。** `marmalade volume`(約1セント)は、トラッキング中の各トピックと各ブランドについて、人々がAIツールにどのくらいの頻度で尋ねているかを推定します。需要の大きいトピックは、アクションがプランの上位に上がります。
- **サイトに来るAIボット。** `marmalade traffic access.log` は、お使いのサーバーログを読みます。どのAIボットがどのページを読んだか、どのページでエラーが出たか、AIの回答から何人が訪れたかがわかります。無料で、どこにも何も送りません([ログの取得方法](docs/traffic.md))。
- **共有用カード。** `marmalade card` は回答から「AIが挙げる名前」の画像を描き、あなたのブランドをオレンジで示します。無料です。
- **README用バッジ。** `marmalade badge` は、AIの回答のうちどれだけがあなたを挙げたかを示すバッジを書き出し、定期スキャンがそれを最新に保ちます。無料です。
- **自分のコーディングエージェントをエンジンに。** `engines` に `claude_code`、`codex`、`gemini_cli` を加えると、同じ質問があなたのマシン上のそのエージェントにも送られ、開発者向けツールはコーディングエージェントに推奨されているかを確認できます。それぞれあなた自身のプランを使い、Treg は通りません。
- **自分のルーターのキーをエンジンに。** OpenRouter のキー、または OpenAI 互換のアドレスがあれば、`engines` に `api:` とモデル名を加えるだけで、質問はあなたのアカウントでそのモデルに送られます。Treg のキーは要りません。これは API の回答で、アプリが見せる回答とは異なるため、レポートでは分けて表示します。[設定方法](docs/own-key.md)
- **データをファイルで。** `marmalade export` は、数値、プラン、保存済みのすべての回答をCSVで書き出します。`marmalade report --md` は、プルリクエストやwikiに使える短縮版をMarkdownで書き出します。
- **複数のクライアント。** Agency Mode(`marmalade agency`)は、代理店の全クライアントを1つのフォルダで運用します。クライアントの登録、見込み客ごとの1ページ、自社ブランドのレポート、そしてどのクライアントに手当てが必要か、その理由を示すHQ([ガイド、英語](docs/agencies.md))。使わない場合も、`marmalade overview` が全クライアントを1枚のページにまとめます。
- **絞り込めるレポート。** 質問の表は、トピック、ペルソナ、エンジンで自分で絞り込めます。検索ボックスは、質問とその下の回答から語を探します。
- **あなたの言語のレポート。** ラベルと文章は、日本語、スペイン語、フランス語、ドイツ語、ポルトガル語、中国語でも用意されています。marmalade.tomlの `language`、または `[report] language` に従います。
- **1つのプロジェクトで複数の国。** 質問に独自の `country`（と `language`）を付けると、その国の買い手として質問されます。レポートは数値を国別に分け、質問の表は国で絞り込めます。同じ言葉でも国が違えば別の質問です。
- **お手持ちの質問。** `marmalade add-prompt --from export.csv` は、ほかのトラッカーやスプレッドシートから書き出した一覧を取り込みます。`marmalade suggest --from calls.txt` は、営業通話のメモやサポートチケットをエージェントに渡し、購入者が自分の言葉で尋ねる質問を抜き出させます。

## エージェントから使う

`marmalade init` は、プロジェクトの設定と同時にAIエージェントも接続します。Claude Code、Cursor、VS Codeがフォルダを開くときに読むMCP設定(MCPは、エージェントがツールを呼び出すための標準的な方法です)と、どのコマンドに費用がかかるかをあらゆるエージェントに伝える `AGENTS.md` を書き出します。既存のプロジェクトには `marmalade connect` で同じことができます。エージェントが必要とするすべてのコマンドは、`--json` を付けるとJSONを出力します。ほかのMCPクライアントでは、サーバーを自分で追加してください。

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

このサーバーは公式の [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) に `io.github.AlexjComeau/marmalade` として、また [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade) にも掲載されています。

プラグインは、同じツールに加えて、4つのコマンド `/marmalade:setup`、`/marmalade:report`、`/marmalade:next-action`、`/marmalade:build-page` を追加します。どれも、先にMarmaladeをインストールしておく必要があります。

| エージェント | インストール |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`、その後 `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`、その後 `/plugins` からMarmaladeをインストール |
| Cursor | [plugin](plugin/)フォルダを `~/.cursor/plugins/local/marmalade` にコピーし、Developer: Reload Windowを実行します。下のボタンはMCPサーバーだけを追加します。 |
| その他のエージェント | `npx skills add AlexjComeau/marmalade` で下の4つのスキルをインストールします(Node.js 22.20以降が必要です) |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="MarmaladeのMCPサーバーをCursorに追加" height="32"></a>

### エージェント向けスキル

| スキル | エージェントができること |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | トラッキングを設定し、最初のスキャンの費用を見積もり、あなたの承諾を得て実行し、レポートを読む |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | AIボットがサイトを読み取れるかを確認し、妨げているものを直す。無料 |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | ログから、どのAIボットが訪れ、AIの回答から誰が来たかを読む。無料 |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | 取りこぼしている質問を、ブリーフ、ページ、チェック済みの下書きに変える |

Node.js 22がありませんか。[plugin/skills](plugin/skills/)のフォルダを、エージェントのスキルフォルダにコピーしてください。たとえばClaude Codeなら、プロジェクトの `.claude/skills/` です。

これらのツールは、プロジェクトの設定、保存済みの回答の読み取り、プランの実行、ブリーフの作成、下書きのチェックを行います。`/marmalade:build-page` はページを書き、指示があったときだけプルリクエストとして公開します。お金を使うMCPツールはありません。費用がかかるコマンドは、有料と明示されてエージェントに届きます。エージェントは、費用をあなたに伝え、あなたが承諾したあとにだけ実行します。`get_report` はレポートのページと数値をエージェントに渡すので、アーティファクトやキャンバス、プレビュー画面を持つエージェントはそこにレポートを表示します。ほかのクライアントの設定方法と、ツールの全一覧: [docs/agent.md](docs/agent.md)。

## 費用

コーディングエージェントは、お使いのプラン以外に費用がかかりません。購入者が使うアプリの場合、支払うのはTregへの呼び出し料金だけです。ほかの費用はありません。次は、設定チェック(`marmalade doctor`)と `--dry-run` が使う、1回答あたりの見積もりです。

| エンジン | 1回答あたり |
| - | - |
| Google AI Mode、Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

最初の6つのエンジンで50個の質問を実行すると、300回答で1回のスキャンあたり約$1.12です。毎週なら月約$4.80、毎日なら月約$34です。Claudeは初期設定ではオフです。Claudeの1回答の費用が、ほかの6つのエンジンの合計より高いためです。Tregは各呼び出しの実際の費用を報告し、Marmaladeはそれを回答ごとに保存します。`marmalade.toml` の `max_cost` で、1回のスキャンの上限を設定します。見積もりが上限に収まる場合にだけ、呼び出しが開始されます。26 November 2026の実際の呼び出しから測定した価格と、各エンジンのTregツールは、[docs/engines.md](docs/engines.md)にあります。

お金がかかる可能性のあるコマンドは5つあります。どれも、何かを呼び出す前に、費用と、誰が請求するかを表示します。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan、run、volume、init --site、draftは費用がかかる場合があり、先に費用と請求元を表示します。コーディングエージェントにTregの費用はかかりません。お使いのプランで動くためです。それ以外のコマンドとすべてのMCPツールは無料で、max_costがすべてのスキャンに上限を設けます。">
  </picture>
</p>

Claudeは、有料トラッカーが最も高く課金するエンジンです。Jamはこれをアドオンとして販売しています。26 November 2026にJamの計算ツールが表示したどの規模でも、Marmaladeの7エンジン分の請求額全体が、そのアドオン単体より低くなりました。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="7つのエンジンで、すべての質問を1日おきに実行した場合の月額費用。50個の質問: Jam $282、Marmalade $66。200個の質問: Jam $591、Marmalade $262。400個の質問: Jam $1,003、Marmalade $525。いずれの場合も、Marmaladeの請求額全体が、JamのClaudeアドオン単体より低くなります。">
  </picture>
</p>

## ホスト型トラッカーとの比較

Jam、Peec AI、OtterlyAI、Profoundが各社のサイトに掲載している内容(26 November 2026に確認)と、Marmaladeの内容を比べます。全プランと機能を、製品名を挙げて比較した内容: [docs/compare.md](docs/compare.md)。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="同じトラッキングの月額：Jam Starting out は$144、Marmaladeなら約$4.80。Peec AI Starter は$95、約$7.40。OtterlyAI Standard は189ユーロ、約$26。価格は2026年11月26日時点。">
  </picture>
</p>

| | Marmalade | ホスト型トラッカー |
| - | - | - |
| 価格 | API呼び出し料金のみ。6つのエンジンで毎週50個の質問を実行して月約$4.80 | サブスクリプション。掲載されているプランで月€29から$974、または見積もり |
| データ | すべての回答を完全な形で、お使いのマシン上のSQLiteファイル1つに保存 | 各社のクラウド上 |
| Claude | 原価で、1回答あたり約6.5セント | アドオン、クレジット3倍消費、またはEnterpriseのみ |
| サイトに来るAIボット | お使いのサーバーログから、無料 | Peec AI、OtterlyAI、Profoundに含まれる |
| トピックの需要 | AI検索ボリューム、1回の更新で約1セント | Peec AIとProfoundに含まれる |
| ページ制作 | ブリーフ、求めれば最初の下書き、下書きチェック、エージェントがプルリクエストを作成 | JamとProfoundがページの下書きを作成 |
| エージェント | MCPサーバー、4つのエージェントスキル、Claude Code・Codex・Cursorのプラグイン、`--json` 出力、AGENTS.md | 4社すべてがMCPに対応 |
| チームログイン、AIショッピング | 未対応 | ログインは4社すべて、ショッピングはPeec AIとProfound |
| ソース | オープンソース、MIT | クローズド |

## ほかのオープンソースのツール

AIがあなたについて何と言っているかを無料で確かめる方法は、Marmaladeだけではありません。

**APIキーなしで最初の監査をするなら、Jamの[OpenAEO](https://github.com/wespreadjam/openaeo)（MIT）から始めてください。**
Claude Codeのスキルで、Claudeの回答は自分で取得し、ChatGPT、Copilot、Gemini、GoogleのAI Mode、Perplexityの回答はあなたが貼り付けます。そのうえで回答を採点し、サイトを点検して、直すべき点を一覧にします。Jamのメモと、顧客監査から起こした実例も付属しています。

Marmaladeはそこから先を担います。同じ質問を毎週7つのエンジンに投げ、回答を代わりに集めて、すべて保存します。

自分でホストできるトラッカーが、ほかに3つあります。

- **[Elmo](https://github.com/elmohq/elmo)**（MIT）: 各質問を1日に何度も投げ、回答をPostgreSQLに保存するウェブアプリ。スクレイピングサービスがChatGPT、Gemini、Googleの各アプリを読みます。
- **[Limelit Open](https://github.com/limelit-co/open)**（Apache-2.0）: ダッシュボード、MCPサーバー、SQLiteファイルを備えた単一のプログラム。APIキー1つで始められ、スクレイパーがCopilotとGoogleのAI回答を加えます。
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)**（MIT）: ChatGPT、Gemini、Google AI Mode、Perplexityに対応したダッシュボード、コマンドライン、MCPサーバー。回答はBright Data経由で集め、結果は既定でブラウザ内に残ります。

そのほかのトラッカーと、サイト側の無料ツールは[docs/alternatives.md](docs/alternatives.md)にあります。

## 作った理由

私はゴートゥーマーケット担当のエンジニアです。何か月も前から毎週、主要なAIエンジンすべて（ChatGPT、Claude、Gemini、Perplexity、Copilot、GoogleのAI）に購入者が尋ねそうな質問を投げかけ、どのブランドが挙げられるか、どのページが引用されるか、AI検索からの流入がどこから来ているかを確かめてきました。毎回何かしらの学びがあり、方法を改善し続けてきました。より良い質問、何を言及として数えるかのより厳しい判定、そして何から直すべきかのより明確な順序です。

同じ数か月の間に、これをサービスとして売る会社が増えました。私の考えでは、そのほとんどは若い会社には手の届かない価格です。しかし、その裏にある作業はAPI呼び出しの組み合わせで、小規模な構成なら月数ドルで済みます。上の表のとおりです。そこで、まさにその費用だけで使えるMarmaladeを作りました。お使いのマシンで動作し、すべての回答を開けるファイルに保存し、回答を修正すべき点の短い優先順位付きリストに変えます。高価なAEOサービスに費用をかけられなくても、この仕事をきちんとやりたいチームのために作りました。無料のオープンソースで、支払うのはAPI呼び出しの料金だけです。

あなたもグロースのシステムを作っているなら、何をトラッキングしているかぜひ聞かせてください。[GitHub](https://github.com/AlexjComeau)で見つけられます。

## お使いのマシンから出ていくもの

Marmaladeには、独自のサーバーもアカウントもテレメトリーもありません。質問の送り先は、どう尋ねるかによって変わります。

- お使いのマシン上のコーディングエージェントは、質問をその開発元(Anthropic、OpenAI、Google)に送ります。そのエージェントでのご自身のアカウントで行われ、Marmaladeのキーは一緒に送られません。
- Tregのキーを使う場合、質問、国、言語はTregに送られ、Tregが各エンジンに渡します。
- 採点では、質問、回答、ブランド名、事実ファイルがTreg経由でJevに送られます。
- `init --site` はトップページを読みます。`volume` はトピックとブランド名を送ります。Slack、Discord、Teamsにメッセージが届くのは、webhookを設定した場合だけです。
- `draft` は、ページのブリーフと事実ファイルをTreg経由でClaudeに、またはお使いのマシンのコーディングエージェントに送ります。実行したときだけです。

それ以外はすべて、プロジェクトフォルダに残ります。完全な一覧は[SECURITY.md](SECURITY.md)にあります。[PRIVACY.md](PRIVACY.md)はプライバシーに関する説明です。何がお使いのマシンから出るか、何がどこに保存されるかを記しています(英語)。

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
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - これらのツールを使ったゴートゥーマーケット業務のTreg公式ガイド

## FAQ

**有料のAI可視性トラッカーに、無料のオープンソース代替はありますか。** はい。MarmaladeはMITライセンスで、サブスクリプションなしでお使いのマシンで動作します。支払うのはAPI呼び出しの料金だけです。APIキーなしで一度だけ監査するなら、JamのOpenAEOを試してください。ほかのオープンソースのツールは[docs/alternatives.md](docs/alternatives.md)にあります。

**大規模になると、費用はどう比較できますか。** 規模が大きくなると差は縮まります。1日1,000個の質問を実行すると、API料金は決して小さくありません。全プラン、算出方法、そして有料トラッカーの価格で得られてMarmaladeにできないことは、[docs/compare.md](docs/compare.md)にあります。

**AIの回答が毎回変わるのに、数値は信頼できますか。** ばらつきの幅と合わせて読んでください。すべての可視性の数値には幅が付いていて、その範囲内の変動は偶然です。

Windowsを含む、そのほかの質問: [docs/faq.md](docs/faq.md)。問題が起きたとき: [docs/troubleshooting.md](docs/troubleshooting.md)。

## ドキュメント

| はじめに | 本番で使う | リファレンス |
| - | - | - |
| [最初の10分](docs/quickstart.md) | [毎日のレポートをSlack、Discord、Teamsで](docs/slack.md) | [すべてのコマンド](docs/commands.md) |
| [回答からページへ](docs/next-steps.md) | [スケジュール実行](docs/schedule.md) | [すべての設定キー](docs/configuration.md) |
| [FAQ](docs/faq.md)と[用語集](docs/glossary.md) | [エージェントから使う](docs/agent.md)、[Museから使う](docs/muse.md) | [数値の算出方法](docs/scoring.md) |
| [トラブルシューティング](docs/troubleshooting.md) | [有料トラッカーの費用](docs/compare.md)、[ほかのオープンソースのツール](docs/alternatives.md) | [エンジンと費用](docs/engines.md)、[内部構成](docs/architecture.md) |
| [実際のレポート例](examples/live-report/)、[AIが挙げる名前](examples/who-gets-named/) | [サイトに来るAI](docs/traffic.md)、[効果はあったか](docs/impact.md) | [AIエージェント向けの注意事項](AGENTS.md) |

## Marmaladeが担う範囲

Marmaladeが提供するのは、プラン、ブリーフ、エージェント向けの指示、求めたときの最初の下書き、下書きチェックです。ページを仕上げるのは、あなた、ライター、またはお使いのエージェントです。エージェントがプルリクエストを開くのは、あなたが指示したときだけです。レポートはファイルで、スケジュール実行はcron、launchd、Windowsのタスクスケジューラ、またはGitHub Actionで行います。

## プロジェクト内のファイル

`marmalade.toml` には、ブランド、競合、エンジン、質問を記録します。各質問は `[[prompt]]` エントリです。`facts.md` には、あなたの製品について正しい内容を記録します。これにより、誤った回答を見つけられます。`marmalade.db` には、尋ねたこととその回答のすべてが入っていて、`marmalade export` でCSVとして書き出せます。追加したキー(Tregのものも、ルーターのものも)は `.env` に保存されます。

[クイックスタート](docs/quickstart.md) - [トラブルシューティング](docs/troubleshooting.md) - [変更履歴](CHANGELOG.md) - [コントリビューション](CONTRIBUTING.md) - [セキュリティ](SECURITY.md) - [プライバシー](PRIVACY.md) - MITライセンス。
