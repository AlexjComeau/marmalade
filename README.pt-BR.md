<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade: descubra quais marcas a IA recomenda aos seus compradores.">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;Português&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center"><sub>Esta é uma tradução. A versão atual é o <a href="README.md">README em inglês</a>.</sub></p>

<p align="center">Criado por <a href="https://github.com/AlexjComeau">Alex Comeau</a></p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="Testes"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="Licença MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 ou mais recente">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="Sem dependências">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="Respostas avaliadas pelo Jev 1.14"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Marmalade no Glama"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/demo/">Relatório de demonstração</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://alexjcomeau.github.io/marmalade/guides/">Guias</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">Documentação</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">Comparação</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">Changelog</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">Discussões</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## Pare de pagar centenas de dólares por AEO / GEO.

**O Marmalade é um rastreador de visibilidade em IA gratuito e open source: ele faz ao ChatGPT, ao Gemini, ao
Perplexity e a outros quatro mecanismos de IA as perguntas que os seus compradores fazem, mostra quais marcas eles
recomendam e ranqueia o que escrever ou corrigir para que citem você também.**

**Deixe com o seu agente.** Cole uma linha no Claude Code, Codex, Cursor ou qualquer agente de código:

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

Cerca de 15 minutos depois, por $0, seu agente volta com:

| | |
| - | - |
| **Uma nota de prontidão para IA, com as correções** | Até 19 verificações para saber se os bots de IA conseguem acessar e ler o seu site, uma nota de 0 a 100 com a posição dela entre sites de startups, e um rascunho de cada correção que ele consegue escrever, com um checklist que termina em um só pull request |
| **Uma verificação de identidade** | Se a sua página inicial diz a um mecanismo qual empresa você é, os sites que usam o mesmo nome que você e o JSON-LD para colar |
| **Um rascunho de llms.txt** | O índice simples das suas páginas principais, que os agentes leem primeiro, redigido a partir do seu sitemap |
| **Gêmeos em Markdown** | Uma cópia em Markdown de cada página, o texto que os bots de IA leem com mais facilidade |
| **Uma primeira olhada** | Dez perguntas dos seus compradores, feitas pelo agente de código que você já tem, e um relatório de quem é citado |
| **O plano** | O que escrever ou corrigir primeiro, ranqueado por quantas respostas cada ação alcança |

Sem conta, sem cartão e sem chave. A primeira olhada precisa do Claude Code, do Codex ou do Gemini CLI com login
feito na sua máquina. Ela roda no plano que você tem com ele, por isso o seu agente pergunta antes de começar. As
respostas vêm do modelo do próprio agente, que pode divergir do que o app do ChatGPT mostra, e o relatório as
identifica assim. Um site que não mostra texto nenhum antes de o JavaScript rodar recebe essa correção primeiro, e os
gêmeos em Markdown depois. Adicione uma chave quando quiser as respostas dos próprios apps. O [AGENTS.md](AGENTS.md)
é o roteiro que o seu agente segue, passo a passo.

Tem uma agência que vende trabalho de busca com IA? Cole esta linha no lugar da outra, e o seu agente configura o
[Agency Mode](#agency-mode) com os seus primeiros clientes:

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

Como configurar no Claude Code, do início ao fim (1:37):

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

Para AEO (otimização para mecanismos de resposta), é uma alternativa open source ao Profound, ao Peec AI e ao Jam.
Ele roda na sua máquina e guarda todas as respostas. Para acompanhar os apps que os compradores usam, você paga só
pelas chamadas de API: cerca de **$4.80 por mês** para 50 perguntas em seis mecanismos toda semana. O plano de
entrada do Jam anuncia o mesmo acompanhamento por $144 por mês ([todos os planos comparados](docs/compare.md)).

<p align="center">
  <img src="docs/demo.gif" width="800" alt="Um comando cria um projeto de exemplo e depois abre o relatório: notas, uma linha de tendência e um ranking">
</p>

Veja antes de instalar: [o relatório de demonstração](https://alexjcomeau.github.io/marmalade/demo/) ou
[um relatório real sobre o PostHog](https://alexjcomeau.github.io/marmalade/posthog/) ([arquivos do relatório](examples/live-report/)),
que reuniu 118 respostas de cinco mecanismos e custou 20 centavos. Há também cards que mostram
[quem a IA cita](examples/who-gets-named/) em analytics de produto, CRMs e email marketing.

## Primeiros passos

Para rodar você mesmo, instale pelo terminal:

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

Não conhece o pipx? [Instale-o primeiro](https://pipx.pypa.io). Com o uv: `uv tool install marmalade-ai`. Atualize depois com `pipx upgrade marmalade-ai` e
remova com `pipx uninstall marmalade-ai`. As notas sobre Windows estão no [FAQ](docs/faq.md). Sem terminal?
[O template](https://github.com/AlexjComeau/marmalade-template) roda o Marmalade toda semana nas máquinas do GitHub, configurado
pelo navegador, e [o template para agências](https://github.com/AlexjComeau/marmalade-agency-template) faz o mesmo para cada cliente.

Autocompletar com Tab para bash, zsh e fish: [docs/completion.md](docs/completion.md). `marmalade docs` imprime os
guias que vieram com a versão que você instalou, para você ou para o seu agente:
[docs/docs-command.md](docs/docs-command.md).

1. **Dê uma nota ao seu site, de graça.** `marmalade audit yoursite.com` faz até 19 verificações para saber se os
   bots de IA conseguem ler o seu site, dá uma nota de 0 a 100 e diz que parcela de um conjunto de sites de startups
   tirou menos ([quais sites](docs/benchmark.md)). Acrescente `--kit fixes` e ele grava em uma pasta um rascunho de
   cada correção que consegue fazer, com um checklist que termina em um só pull request. Acrescente `--all` para ler
   até 500 páginas do seu sitemap (`--pages` aumenta esse limite para até 5.000) e apontar as que os bots de IA não
   conseguem ler ou usar, `--vs rival.com` para colocar o seu site ao lado de até quatro outros, verificação por
   verificação, ou `--html` para gravar a auditoria como uma página para repassar ([a auditoria](docs/audit.md)).
   Não precisa de chave nem de projeto. `marmalade gate` roda a mesma verificação em cada pull request e reprova os
   que pioram o resultado ([o gate](docs/gate.md)).
2. **Escolha como o Marmalade pergunta.** Não há conta do Marmalade, e você pode misturar as três formas em um mesmo projeto.

   | | O que responde | Quanto custa |
   | - | - | - |
   | **Seu agente de código**: Claude Code, Codex ou Gemini CLI | o modelo do próprio agente, a partir do que ele sabe | nada além do seu plano, sem chave |
   | **Sua chave de roteador**: OpenRouter ou a sua | qualquer modelo por API | os preços do seu roteador |
   | **Uma chave do [Treg](https://treg.to)** | os apps que os compradores usam: ChatGPT, Gemini, Perplexity, Google AI Mode e AI Overviews, Copilot, Claude | por resposta, a maioria por menos de um centavo |

   As respostas de um agente de código não são as do app do ChatGPT, então o relatório as mantém separadas.
   Só uma chave do Treg chega aos apps em si ([o que cada forma mede](docs/own-key.md)). Ou pergunte você mesmo,
   de graça: `marmalade paste` grava as perguntas desta semana em um arquivo, você faz cada uma no ChatGPT, no
   Gemini ou no Google e cola as respostas de volta, e `marmalade paste --import FILE` as guarda como se viessem de um scan.
3. **Configure e dê uma primeira olhada.** `marmalade start yoursite.com` descobre o que você tem. Com o Claude
   Code, o Codex ou o Gemini CLI conectado e sem chave, ele oferece usar o agente (`--engine claude_code`, `codex` ou
   `gemini_cli` o escolhe sem perguntar); com uma chave do Treg, pede a chave com a digitação oculta e a salva no
   arquivo `.env` do projeto. Depois que você disser sim, ele monta um rascunho com os seus concorrentes e cerca de
   25 perguntas a partir da sua página inicial. Em seguida oferece uma primeira olhada: 10 perguntas no seu agente,
   ou no ChatGPT, no Google AI Overviews e no Perplexity por cerca de 5 centavos com uma chave. Ele pergunta antes de
   cada etapa que gasta e abre o seu relatório no final.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="marmalade start sem chave do Treg e com o Claude Code na máquina: ele oferece o Claude Code, monta com ele 5 concorrentes e 25 perguntas, faz 10 perguntas no seu próprio plano sem custo do Treg e escreve o seu relatório. O Codex e o Gemini CLI funcionam do mesmo jeito.">
  </picture>
</p>

4. **Revise o rascunho e depois escaneie tudo.** O `start` cria uma pasta de projeto, `marmalade-yoursite-com`. Leia
   o `marmalade.toml` dela, o arquivo que lista a sua marca, os concorrentes e as perguntas. Corrija qualquer concorrente que ele tenha
   errado e corte as perguntas que nenhum comprador faria. Depois:

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   O `marmalade run` mostra o preço antes e para ao chegar no `max_cost` do marmalade.toml. O `marmalade schedule` agenda a execução: uma
   linha de cron, um job launchd do macOS, uma tarefa agendada do Windows ou um [workflow do GitHub Actions](examples/scheduled-scan/marmalade.yml)
   que roda com o seu computador desligado. Coloque um webhook do Slack, do Discord ou do Teams no `.env` e cada execução
   publica ali os números principais ([dois minutos de configuração](docs/slack.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="Os cinco passos e seus comandos: configurar (init, doctor), escanear (scan), ler (report, changes), corrigir (plan, why, verify), repetir (run, schedule, slack).">
  </picture>
</p>

Ainda sem chave? `marmalade demo --open` cria um projeto fictício e abre o relatório dele. Em um projeto, rodar só
`marmalade` mostra em que pé as coisas estão e o que rodar em seguida. [Seus primeiros dez minutos](docs/quickstart.md)
tem um caminho curto para uma empresa de software, um negócio local, uma agência e um projeto open source. Os termos do produto, como primeira
olhada, plano e briefing, estão definidos no [glossário](docs/glossary.md).

## Como funciona

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="Suas perguntas são feitas de uma de três formas: por um agente de código que você já tem, sem chave; com uma chave do Treg, para os apps que os compradores usam, como ChatGPT, Gemini e Google; ou com uma chave de roteador sua, para qualquer modelo por API. Cada resposta fica guardada na sua máquina. A partir das respostas você recebe o relatório, o plano e um servidor MCP para o seu agente.">
  </picture>
</p>

O Marmalade faz cada pergunta da forma que você escolheu e guarda a resposta completa na sua máquina. Todo o resto,
das notas ao plano, é calculado a partir dessas respostas guardadas, e o relatório diz de que forma cada resposta
foi feita: App, API ou Agente de código.

Com uma chave do Treg ou do OpenRouter, cada resposta é avaliada uma vez pelo [Jev](docs/judging.md), um modelo de
decisão da TypeSafe, por cerca de $0.0001 a resposta. O Jev decide a quais marcas uma resposta realmente se refere,
para que uma palavra comum, ou outra empresa com o seu nome, não seja contada como menção a você. Ele também avalia como a resposta
descreve cada marca, qual delas ela recomenda e se ela acerta os seus fatos. O Jev devolve rótulos e
probabilidades, nunca texto próprio, e a versão do modelo é guardada junto com a nota
([o que é perguntado ao Jev, palavra por palavra](docs/judging.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start lê seu site em uma única chamada, por menos de um centavo, e rascunha 5 temas com 5 formulações cada. Um tema, agency crm, aberto: uma formulação que cita seu nicho, um caso específico, uma formulação “best”, uma no estilo de chat e uma pergunta de como fazer. Nenhuma pergunta cita você ou um concorrente.">
  </picture>
</p>

## O que você recebe

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="O relatório do marmalade com dados de demonstração: um resumo de uma frase, as três primeiras ações, visibilidade, parcela de citações, posição média, uma linha de tendência e um ranking">
  </picture>
</p>

### Três números

| Número | Significado |
| - | - |
| Visibilidade | A parcela das respostas que citam você |
| Parcela de citações | A parcela das respostas que linkam para o seu site |
| Posição média | Onde você aparece entre as marcas acompanhadas, quando é citado |

Uma visibilidade de 40% significa que 40 de cada 100 respostas contadas citaram você. As respostas variam de um scan para o
seguinte, então cada número traz uma faixa de ruído, e uma variação menor que a faixa é marcada como "dentro do ruído".
Perguntas que já citam você ou um concorrente são feitas, mas ficam fora das notas, de modo que os números
vêm de perguntas em que qualquer marca poderia ganhar. Cada número é calculado a partir de respostas como esta
([como, em detalhe](docs/scoring.md)):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="Uma resposta de IA inventada para 'melhor crm para uma agência pequena' que cita três marcas, com a Lumen em segundo, cita um link do próprio site da Lumen e é avaliada quanto ao tom, e como isso entra em Visibilidade, Parcela de citações e Posição média.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="Uma visibilidade de 43% em 118 respostas tem uma faixa de mais ou menos 9 pontos, de 34% a 52%. Na comparação com o scan seguinte, ir a 47% fica dentro do ruído e ir a 58% é uma mudança real. Com mais respostas a faixa estreita: mais ou menos 19 com 25, 9 com 118 e 6 com 300.">
  </picture>
</p>

### Quem é citado, e como

- **Um ranking** com os concorrentes que você escolher, com o share of voice de cada marca, uma linha de tendência e
  detalhamentos por mecanismo, tema, pergunta, etapa do comprador, quem pergunta e público.
- **Um mapa de concorrentes desde o primeiro relatório.** Ele mostra quem as respostas citam em cada tema, incluindo nomes
  que você ainda não acompanha. `marmalade discover` lista esses nomes, e `marmalade add-competitor` passa a acompanhar um deles
  relendo as respostas que você já tem, então nada é perguntado de novo.
- **Como a IA descreve você.** A frase mais recente que cada mecanismo escreveu sobre você, lado a lado, com o tom
  de cada menção. As respostas que citam você são conferidas com o seu `facts.md`, e um preço errado, um plano errado
  ou a descrição de outro produto é sinalizado.
- **Seu nicho e o resto.** Defina `niche` (ou deixe o Marmalade identificá-lo nas suas perguntas) e o relatório
  divide os seus números entre as perguntas que o citam e o resto.
- **O que as respostas de IA instalam.** Se você publica um pacote, `marmalade picks` lista os pacotes que as
  respostas guardadas instalam ou importam, com os agentes de código primeiro. Declare os seus em `packages` no
  marmalade.toml e ele mostra também o que foi escolhido quando não foi o seu ([como](docs/picks.md)). Grátis.
- **As respostas em si.** Abra qualquer pergunta no relatório para ler o que cada mecanismo disse, com todas as marcas
  acompanhadas destacadas, e as páginas que ele citou, agrupadas por tipo: seu site, sites de concorrentes, sites de avaliação,
  comunidade e docs.

### O que corrigir

`marmalade analyse` transforma as respostas no plano: ações ranqueadas de cinco tipos.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="Cada uma das cinco coisas que as respostas podem mostrar leva a um tipo de ação (Escrever uma página, Corrigir uma página, Configuração do site, Entrar em uma lista, Participar de uma discussão). O plano as ranqueia pela parcela das respostas que tocam, com os bots de IA bloqueados primeiro.">
  </picture>
</p>

Toda ação diz quantas respostas estão por trás dela e vem com instruções que você pode entregar ao seu próprio agente de IA.
`marmalade next` diz o que vale a pena fazer agora. `marmalade brief ID` escreve um briefing de página a partir das
respostas e das páginas que os mecanismos citam: quem é citado no seu lugar, o que essas páginas têm e a sua não,
um esboço e os fatos que você pode usar. O seu agente ou um redator escreve a página, ou `marmalade draft ID`
escreve um primeiro rascunho a partir do briefing e dos seus fatos, pelo Treg ou por um agente de código na sua
máquina. Para uma ação que pede a um site que inclua você, ou que corrija o que ele diz sobre você,
`marmalade draft ID` escreve em vez disso o e-mail a enviar: é grátis, e nada é enviado. A conferência do rascunho, `marmalade check draft.md --for ID`, compara qualquer rascunho com o briefing
e lista todo número que não estiver no seu arquivo de fatos.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="O ciclo: escanear, decidir com marmalade next, receber um briefing, o seu agente escreve a página, conferir o rascunho, verificar no próximo scan.">
  </picture>
</p>

`marmalade why ID` lê as páginas que os mecanismos citam para uma pergunta e lista como elas diferem da sua,
como uma tabela comparativa, um FAQ, preços, uma data ou dados estruturados. Mostra o que essas páginas têm; não
consegue dizer por que um mecanismo as escolheu. Quando a página estiver no ar, marque-a com
`marmalade action ID --status shipped --url https://...`, continue escaneando, e `marmalade verify` diz
se as respostas mudaram ou se a nova página foi citada. O ciclo completo, passo a passo:
[docs/next-steps.md](docs/next-steps.md).

### Alertas, dados e extras

- **Alertas.** Uma pergunta perdida em três mecanismos, um fato errado ou um mecanismo fora do ar aparecem no topo do relatório,
  do resumo e da mensagem no Slack, no Discord ou no Teams. `marmalade changes` imprime o que mudou desde o último scan.
- **O que as respostas guardadas já dizem.** O relatório também mostra quão favoráveis são as menções a cada marca
  ao longo do tempo, as perguntas que você quase tem (o seu site citado mas não nomeado, ou um concorrente citado só
  um pouco mais que você), de onde cada mecanismo tira as suas respostas por tipo de site, as páginas de terceiros em
  que os mecanismos se apoiam e ao lado de quem elas o nomeiam, e, desde o último scan, as suas páginas que passaram a ser citadas
  por menos respostas e as páginas de concorrentes citadas pela primeira vez. Tudo a partir das respostas que você já tem,
  sem perguntar nada de novo.
- **Um rascunho de llms.txt.** `marmalade llms-txt yoursite.com` escreve o índice simples das suas páginas principais
  que os agentes de IA leem primeiro, a partir do seu sitemap e do título e da descrição de cada página. É grátis,
  não precisa de projeto e é um rascunho para ler antes de publicar.
- **Quem você é, para um mecanismo.** `marmalade identity yoursite.com` verifica se a sua página inicial diz qual
  empresa você é: dados estruturados, links para os seus outros perfis, um só nome em todo lugar. Lista sites que
  usam o mesmo nome que você, e que um mecanismo pode confundir com você, e redige o JSON-LD para colar. Grátis,
  sem precisar de projeto ([detalhes](docs/identity.md)).
- **Gêmeos em Markdown.** `marmalade twins --from dist` grava ao lado de cada página uma cópia em Markdown puro
  (`/pricing.md` para `/pricing`), o texto que bots e agentes de IA leem com mais facilidade. Também funciona a
  partir de um site no ar, mostra a configuração para Netlify, Cloudflare, Vercel, Next.js, nginx ou GitHub Pages e
  confere se o GPTBot consegue acessá-las ([detalhes](docs/twins.md)).
- **Um robots.txt que deixa entrar os bots de resposta.** `marmalade robots yoursite.com` redige o seu robots.txt com
  a menor mudança que permite aos bots que respondem perguntas ler o site. Todas as regras que você escreveu para
  outros crawlers continuam, e bloquear os bots que só coletam dados de treinamento é decisão sua. Grátis, sem
  precisar de projeto.
- **As correções, no código do seu site.** `marmalade fix yoursite.com --dry-run` mostra o que ele gravaria no
  repositório do seu site: robots.txt, llms.txt, llms-full.txt, a chave do IndexNow, o JSON-LD de identidade e a
  verificação de pull request, cada um só onde nada na sua configuração põe o lugar em dúvida. Sem `--dry-run`, ele os grava em um branch novo do
  git. Nunca faz commit nem push, e `marmalade fix --undo` desfaz a última execução ([como](docs/fix.md)). Grátis.
- **Uma vigia no seu site.** `marmalade watch yoursite.com` roda a auditoria gratuita e diz o que mudou desde a
  última execução: uma verificação que agora falha ou piorou, ou uma que voltou a passar. `--cron`, `--launchd`,
  `--windows` ou `--github` mostram ou gravam um agendamento diário, e os alertas vão para o webhook do Slack, do
  Discord ou do Teams que você configurar ([como](docs/watch.md)).
- **Vários sites de uma vez.** `marmalade audit --batch sites.txt --csv scores.csv` dá nota a todos os sites de um
  arquivo e escreve uma linha para cada um. `marmalade indexnow` avisa o Bing, e os mecanismos que leem o IndexNow,
  que uma página é nova ou mudou ([os dois no guia da auditoria](docs/audit.md)).
- **O que o Bing e o Google dizem.** `marmalade webmaster` lê os arquivos que você exporta do relatório AI
  Performance do Bing Webmaster Tools e do relatório de IA generativa do Search Console: citações, as buscas que a
  IA fez, impressões em IA. Cada página aparece ao lado das suas respostas acompanhadas, e as buscas do Bing que você
  não acompanha vêm com o comando para adicioná-las ([como](docs/webmaster.md)).
- **Demanda.** `marmalade volume` estima com que frequência as pessoas perguntam a ferramentas de IA sobre cada tema e cada marca
  que você acompanha, por cerca de um centavo. Temas mais procurados sobem as suas ações no plano.
- **Bots de IA no seu site.** `marmalade traffic access.log` lê os logs do seu próprio servidor: quais bots de IA leem
  quais páginas, onde eles encontram erros e quantas pessoas chegaram a partir de respostas de IA. Se não tiver logs à
  mão, entregue a ele o CSV de fontes ou de referenciadores do Google Analytics 4, do Plausible, do Fathom, do Matomo
  ou do Simple Analytics. É grátis, e nada dos seus logs é enviado a lugar nenhum ([como obter os logs](docs/traffic.md)).
- **Prova de que o trabalho funcionou.** `marmalade proof` lista cada página que você publicou com a visibilidade
  nas perguntas dela antes e desde então, e um trecho das respostas de antes e de agora. O relatório mostra isso
  perto do topo e mostra onde a IA cita você, pergunta por mecanismo, em um mapa de calor.
- **Rivais e os sites onde eles ganham.** `marmalade rivals` mostra as perguntas que cada concorrente domina e as
  páginas com que ele vence cada uma. `marmalade outreach` lista os sites de terceiros que as respostas citam, com que frequência
  eles citam você e o que fazer em cada um.
- **Cards para compartilhar.** `marmalade card` desenha uma imagem de "quem a IA cita" a partir das suas respostas,
  com a sua marca em laranja. `--wins` cria um para cada pergunta em que um mecanismo citou você no último scan e não
  no anterior, e `--animate`, um gráfico da sua parcela mudando scan a scan (MP4 e GIF com Chrome e ffmpeg). Grátis.
- **Um selo para o seu README.** `marmalade badge` escreve um selo que diz em quantas respostas da IA você é
  citado, e o scan agendado o mantém atualizado. `marmalade audit yoursite.com --badge` imprime um com a sua nota de
  prontidão para IA. Os dois são grátis.
- **Agentes de código e modelos de roteador como mecanismos.** Adicione `claude_code`, `codex` ou `gemini_cli` a
  `engines` e as mesmas perguntas vão para esse agente na sua máquina, para que uma ferramenta para desenvolvedores
  veja se os agentes de código a recomendam. Adicione `api:` e o nome de um modelo e elas vão para esse modelo pela
  sua própria chave de roteador. O relatório lista os dois separados das respostas dos apps
  ([como](docs/own-key.md)).
- **Um relatório clicável.** `marmalade ui` abre o relatório como uma página no seu próprio computador: mude o status de
  uma ação, adicione uma pergunta ou um concorrente, atualize o plano e rode a verificação do site, tudo de graça. As
  varreduras e os rascunhos ficam no terminal, com o preço ([como](docs/ui.md)).
- **Seus dados em arquivos.** `marmalade export` grava os números, o plano e todas as respostas guardadas em CSV, e
  `marmalade report --md` grava uma versão curta em Markdown para um pull request ou uma wiki.
- **Vários clientes.** O [Agency Mode](#agency-mode) cuida de uma carteira inteira de clientes a partir de uma
  pasta. Sem ele, `marmalade overview` lê a pasta de projeto de cada cliente e grava uma página com todos.
- **Um relatório que você pode filtrar.** A tabela de perguntas tem filtros próprios por tema, persona e mecanismo, e
  uma caixa de busca encontra uma palavra nas perguntas e nas respostas logo abaixo.
- **O relatório no seu idioma.** Os rótulos e as frases dele também existem em espanhol, francês, alemão, português,
  japonês e chinês, conforme `language` no marmalade.toml ou `[report] language`.
- **Vários países em um projeto.** Dê a uma pergunta o seu próprio `country` (e `language`) e ela é feita como um
  comprador de lá; o relatório separa os números por país e a tabela de perguntas filtra por ele. As mesmas
  palavras em dois países são duas perguntas.
- **Suas perguntas atuais.** `marmalade add-prompt --from export.csv` importa uma lista de outro rastreador
  ou de uma planilha. `marmalade suggest --from calls.txt` entrega notas de ligações de vendas ou tickets de
  suporte ao seu agente, que extrai as perguntas que seus compradores fazem com as próprias palavras.

## Agency Mode

Toque uma operação de busca com IA para os seus clientes a partir de uma pasta. Cole no seu agente de código a linha
para agências que está no topo desta página, ou rode `marmalade agency setup` você mesmo: ele pergunta o nome, o
contato, a cor e o logo da sua agência e quais são os primeiros clientes, monta o rascunho de cada um, oferece um
primeiro scan e abre o HQ. `marmalade agency init` configura só o espaço de trabalho; `agency add` configura cada
cliente a partir da página inicial dele (um site, ou um CSV da sua carteira); `agency pitch prospect.com` gera um
retrato de uma página para uma reunião de vendas: com que frequência a IA cita o prospect, quem ela cita no lugar
dele e os três trabalhos que mudariam isso. `agency run` escaneia todos os clientes ativos dentro dos limites de
gasto mensal e por cliente que você definir, e pergunta antes de gastar. Os relatórios dos clientes levam o seu logo,
a sua cor e o seu contato, e podem ser impressos em PDF; defina `whitelabel = true` e a linha "Feito com Marmalade"
também sai. `agency schedule` roda todos os clientes toda segunda dentro dos seus limites e publica o resumo do HQ
no seu Slack, Discord ou Teams. `agency monthly` grava o relatório mensal de duas páginas de cada cliente,
`agency portal`, uma página por cliente em um link não listado, `agency deck` transforma um pitch em seis slides, e
`agency prospects "dentist" --city Austin` lista as empresas que a IA deixa de fora em uma categoria: os seus leads.
Sem terminal? [O template para agências](https://github.com/AlexjComeau/marmalade-agency-template) roda tudo nas
máquinas do GitHub, configurado pelo navegador.

`agency hq` grava o HQ, o painel da agência para a segunda de manhã: a visibilidade ao longo do tempo em todos os
clientes, cada cliente contra o principal rival, quais clientes precisam de você, os urgentes primeiro, e a regra que
colocou cada um ali (uma queda real, um fato errado, um scan desatualizado, nada publicado, uma renovação chegando sem
alta), a cobertura em cada mecanismo, as renovações, o orçamento e a carteira com as suas tendências, além do quadro
de trabalho: o trabalho de cada cliente por etapa, com a carga de cada responsável.
`marmalade agency demo --open` cria uma agência fictícia com 8 clientes, de graça.
[O guia](docs/agencies.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/agency-hq-dark.png">
    <img src="docs/agency-hq-light.png" width="900" alt="HQ de uma agência de demonstração: números principais, visibilidade ao longo do tempo de cada cliente, cada cliente contra o principal rival e os clientes que precisam de atenção">
  </picture>
</p>

## Use pelo seu agente

`marmalade init` conecta os seus agentes de IA ao configurar um projeto. Ele grava as configurações de MCP que o
Claude Code, o Cursor e o VS Code leem ao abrir a pasta (MCP é a forma padrão de um agente chamar uma ferramenta), e
um `AGENTS.md` que diz a qualquer agente quais comandos custam dinheiro. `marmalade connect` faz o mesmo em um projeto
existente, e `marmalade connect --client NAME` grava as configurações para o Codex, o Gemini CLI, o Zed e outros
agentes ([docs/install.md](docs/install.md)). Todo comando de que um agente precisa imprime JSON com `--json`. O
servidor também oferece as rotinas do plugin como prompts MCP e o relatório, o plano e os fatos como recursos, e
`marmalade schema` descreve todos os comandos para um agente em um único documento JSON. Para outro cliente MCP,
adicione o servidor você mesmo:

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

O servidor está listado no [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) oficial como `io.github.AlexjComeau/marmalade`, e no [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade).

O plugin acrescenta as mesmas ferramentas mais sete comandos: `/marmalade:setup`, `/marmalade:site-check` (as
verificações gratuitas do seu site), `/marmalade:report`, `/marmalade:next-action`, `/marmalade:build-page` e, para
agências, `/marmalade:monday` e `/marmalade:pitch`. Cada um exige que o Marmalade esteja instalado antes.

| Agente | Instalação |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`, depois `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`, depois instale o Marmalade em `/plugins` |
| Cursor | Copie a pasta [plugin](plugin/) para `~/.cursor/plugins/local/marmalade` e rode Developer: Reload Window. O botão abaixo adiciona só o servidor MCP. |
| Outros agentes | `npx skills add AlexjComeau/marmalade` instala as sete skills abaixo (exige Node.js 22.20 ou mais recente) |
| Qualquer outro agente, só o servidor MCP | `marmalade connect --list`, depois `marmalade connect --client NAME` no seu projeto |
| Links de instalação | [VS Code, Kiro, Cursor, LM Studio e Goose](docs/install.md#install-links): um link adiciona o servidor MCP, e depois você informa a pasta do seu projeto |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="Adicionar o servidor MCP do Marmalade ao Cursor" height="32"></a>

### Skills para o seu agente

| Skill | O que seu agente pode fazer com ela |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | Configurar o acompanhamento, calcular o preço de um primeiro scan, rodá-lo com o seu sim e ler o relatório |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | Verificar se os bots de IA conseguem ler o seu site e corrigir o que os bloqueia. Grátis |
| [ai-identity-check](plugin/skills/ai-identity-check/SKILL.md) | Verificar se a sua página inicial diz qual empresa você é e redigir o JSON-LD. Grátis |
| [ai-markdown-twins](plugin/skills/ai-markdown-twins/SKILL.md) | Verificar ou gravar uma cópia em Markdown de cada página para os bots de IA. Grátis |
| [ai-webmaster-reports](plugin/skills/ai-webmaster-reports/SKILL.md) | Ler os números de IA do próprio Bing e do próprio Google nos arquivos que você exporta. Grátis |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | Ler quais bots de IA visitam e quem chega vindo de respostas de IA, a partir dos seus logs. Grátis |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | Transformar uma pergunta que você perde em um briefing, uma página e um rascunho conferido |

Sem Node.js 22? Copie as pastas de [plugin/skills](plugin/skills/) para a pasta de skills do seu agente, por
exemplo `.claude/skills/` no seu projeto para o Claude Code.

As ferramentas configuram um projeto, leem as respostas guardadas, trabalham em cima do plano, escrevem briefings e
conferem rascunhos. Elas também podem rodar a auditoria do site, comparar o seu site com os dos concorrentes, dizer
o que mudou desde o último `marmalade watch` e mostrar o que o `marmalade fix` gravaria, sem gravar. As
verificações do site funcionam em qualquer pasta, sem projeto, e `start_project` cria um projeto para um agente que
não tem terminal. `/marmalade:build-page` escreve a página e a publica como pull request só quando você mandar.
As respostas têm um tamanho pensado para um modelo, com as listas longas vindo página por página, e nenhuma
ferramenta MCP gasta dinheiro. Um comando pago chega ao seu agente marcado como pago, e o agente só o roda depois
de dizer a você o preço e de você dizer sim. `get_report` dá ao seu agente os números do relatório e o caminho da
página que escreveu, então o agente pode dizer onde está o relatório ou abri-lo para você. Configuração para
outros clientes e a lista completa de ferramentas: [docs/agent.md](docs/agent.md).

## Quanto custa

Um agente de código não custa nada além do plano que você tem com ele. Para os apps que os compradores usam, você
paga ao Treg pelas chamadas e mais nada. Estas são as estimativas por resposta que a verificação de configuração
(`marmalade doctor`) e `--dry-run` usam:

| Mecanismo | Por resposta |
| - | - |
| Google AI Mode, Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

Cinquenta perguntas nos seis primeiros mecanismos dão 300 respostas, cerca de $1.12 por scan. Com um scan por semana, são cerca de $4.80
por mês; com um por dia, cerca de $34. O Claude vem desligado por padrão, porque uma resposta do Claude custa mais que os outros
seis mecanismos juntos. O Treg informa o custo real de cada chamada, e o Marmalade o guarda junto com cada resposta.
`max_cost` no `marmalade.toml` limita um scan: uma chamada só começa se a sua estimativa ainda couber sob o limite.
Os preços medidos, de chamadas reais em 26 de novembro de 2026, e a ferramenta do Treg de cada mecanismo estão em
[docs/engines.md](docs/engines.md).

Cinco comandos podem gastar dinheiro, e cada um diz quanto custa, e quem cobra, antes de chamar qualquer coisa:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan, run, volume, init --site e draft podem custar dinheiro e dizem primeiro quanto custam e quem cobra. Um agente de código não custa nada do Treg: roda no seu próprio plano. Todos os outros comandos e todas as ferramentas MCP são grátis, e max_cost limita todo scan.">
  </picture>
</p>

O Claude é o mecanismo pelo qual os rastreadores pagos mais cobram. O Jam o vende como complemento. Em todos os volumes que a
calculadora dele mostrava em 26 de novembro de 2026, a conta do Marmalade com os sete mecanismos ficou abaixo desse
complemento sozinho:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="Custo mensal de fazer cada pergunta a cada dois dias em sete mecanismos. 50 perguntas: Jam $282, Marmalade $66. 200 perguntas: Jam $591, Marmalade $262. 400 perguntas: Jam $1,003, Marmalade $525. Em cada caso, a conta inteira do Marmalade é menor que só o complemento do Claude do Jam.">
  </picture>
</p>

## Ao lado dos rastreadores hospedados

O que Jam, Peec AI, OtterlyAI e Profound listam nos próprios sites, lido em 26 de novembro de 2026 e comparado
com o Marmalade. Todos os planos e recursos, com cada produto nomeado, estão em [docs/compare.md](docs/compare.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="O mesmo acompanhamento, por mês: Jam Starting out $144 contra cerca de $4.80 no Marmalade; Peec AI Starter $95 contra cerca de $7.40; OtterlyAI Standard €189 contra cerca de $26. Preços lidos em 26 de novembro de 2026.">
  </picture>
</p>

| | Marmalade | Os rastreadores hospedados |
| - | - | - |
| Preço | As chamadas de API: cerca de $4.80 por mês para 50 perguntas por semana em seis mecanismos | Uma assinatura: de €29 a $974 por mês nos planos que listam, ou sob consulta |
| Seus dados | Cada resposta, completa, em um único arquivo SQLite na sua máquina | Na nuvem deles |
| Claude | Ao custo, cerca de 6.5 centavos por resposta | Um complemento, o triplo de créditos ou só no Enterprise |
| Bots de IA no seu site | A partir dos logs do seu próprio servidor, grátis | Incluído no Peec AI, no OtterlyAI e no Profound |
| Demanda por um tema | Volume de busca em IA, cerca de um centavo por atualização | Incluído no Peec AI e no Profound |
| Trabalho nas páginas | Um briefing, um primeiro rascunho se você pedir, uma conferência de rascunho, e o seu agente abre o pull request | Jam e Profound redigem páginas para você |
| Agentes | Servidor MCP, sete skills de agente, plugins do Claude Code, Codex e Cursor, saída `--json`, AGENTS.md | MCP nos quatro |
| Logins de equipe, compras por IA | Não implementado | Logins nos quatro; compras no Peec AI e no Profound |
| Código | Open source, MIT | Fechado |

## Outras ferramentas open source

O Marmalade não é o único jeito gratuito de ver o que a IA diz sobre você.

Outros três rastreadores que você pode hospedar por conta própria:

- **[Elmo](https://github.com/elmohq/elmo)** (MIT): um app web que faz cada pergunta várias vezes por dia e guarda cada
  resposta no PostgreSQL. Um serviço de scraping lê os apps do ChatGPT, do Gemini e do Google.
- **[Limelit Open](https://github.com/limelit-co/open)** (Apache-2.0): um único programa com painel, servidor MCP e um
  arquivo SQLite. Começa com uma chave de API, e scrapers acrescentam o Copilot e as respostas de IA do Google.
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)** (MIT): um painel, uma linha de comando e um
  servidor MCP para ChatGPT, Gemini, Google AI Mode e Perplexity, coletados pelo Bright Data. Os resultados ficam no
  seu navegador por padrão.

Mais rastreadores, e ferramentas gratuitas para o lado do site, estão em [docs/alternatives.md](docs/alternatives.md).

## Por que eu criei o Marmalade

Sou engenheiro de go-to-market. Há meses, toda semana, faço a todos os principais mecanismos de IA (ChatGPT,
Claude, Gemini, Perplexity, Copilot e a IA do Google) as perguntas que um comprador faria, para ver quem eles
citam, quais páginas usam como fonte e de onde vem o tráfego da busca com IA. Cada rodada me ensinou algo, e
fui melhorando o método: perguntas melhores, um teste mais rigoroso do que conta como menção e uma ordem mais
clara do que corrigir primeiro.

Nesses mesmos meses, mais empresas começaram a vender isso como serviço e, na minha opinião, a maioria cobra
preços fora do alcance de uma empresa jovem. Só que o trabalho por trás é um conjunto de chamadas de API e, em
uma configuração pequena, elas custam alguns dólares por mês, como mostra a tabela acima. Então construí o
Marmalade para custar exatamente isso. Ele roda na sua máquina, guarda cada resposta em um arquivo que você
pode abrir e transforma as respostas em uma lista curta e ranqueada do que corrigir. Fiz o Marmalade para
equipes que não conseguem justificar um serviço de AEO caro, mas ainda querem fazer esse trabalho bem. É
grátis e open source, e você paga só pelas chamadas de API.

Se você também constrói sistemas de crescimento, quero saber o que você acompanha. Você me encontra no
[GitHub](https://github.com/AlexjComeau).

## O que sai da sua máquina

O Marmalade não tem servidor próprio, nem conta, nem telemetria. Para onde vão as suas perguntas depende de como você pergunta:

- Um agente de código na sua máquina as envia à empresa que o desenvolve (Anthropic, OpenAI ou Google), pela sua
  própria conta nesse agente. Nenhuma chave do Marmalade vai junto.
- Com uma chave do Treg, suas perguntas, país e idioma vão para o Treg, que os repassa a cada mecanismo.
- A avaliação envia a pergunta, a resposta, os nomes das marcas e o seu arquivo de fatos ao Jev, pelo Treg.
- `init --site` lê a sua página inicial, `volume` envia os seus temas e nomes de marcas, e o Slack, o Discord ou o Teams
  recebem uma mensagem só se você definir um webhook.
- `draft` envia o briefing da página e o seu arquivo de fatos ao Claude pelo Treg, ou a um agente de código na sua
  máquina, só quando você o roda.
- Um mecanismo que você nomeia como `api:MODEL` é consultado por um roteador seu, com a sua chave: as perguntas dele
  vão para esse roteador, e não para o Treg ([como](docs/own-key.md)).

Todo o resto fica na sua máquina. A lista completa está em [SECURITY.md](SECURITY.md), e [PRIVACY.md](PRIVACY.md) é a declaração de privacidade: o que sai da sua máquina, o que fica guardado e onde.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="Suas perguntas são feitas de uma de três formas: pelo seu agente de código até a empresa que o desenvolve, na sua conta; pelo Treg até os apps que os compradores usam; ou pelo seu próprio roteador. As respostas voltam para um banco de dados local. A avaliação, o volume e o init --site enviam um pouco mais, o Slack, páginas públicas da web e logs de servidor são opcionais, e não há servidor, conta nem telemetria do Marmalade.">
  </picture>
</p>

Mais sobre o Treg, para as respostas dos próprios apps:

- [treg.to/pricing](https://treg.to/pricing) - quanto custa cada chamada
- [treg.to/docs](https://treg.to/docs) - como funcionam as chaves e as chamadas
- [treg.to/mcp/](https://treg.to/mcp/) - todas as ferramentas do Treg dentro do seu agente, além destas nove
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - o guia do Treg para trabalho de go-to-market com essas ferramentas

## FAQ

**Existe uma alternativa gratuita e open source aos rastreadores de visibilidade em IA pagos?** Sim. O Marmalade tem
licença MIT e roda na sua máquina, sem assinatura. Você paga só pelas chamadas de API. Mais ferramentas open source
estão em [docs/alternatives.md](docs/alternatives.md).

**Quanto custa acompanhar a visibilidade de uma marca na busca com IA?** Com o Marmalade, nada além do seu plano, com
um agente de código que você já tem. Para os apps que os compradores usam, cerca de $1.12 por scan de 50 perguntas
em seis mecanismos: cerca de $4.80 por mês toda semana, cerca de $34 todo dia. Não há assinatura; o custo são as
chamadas de API, e o preço de cada scan aparece antes de ele rodar.

**Quais concorrentes o ChatGPT recomenda no nosso lugar?** O relatório do Marmalade mostra, em cada pergunta, quais
marcas cada mecanismo citou. `marmalade discover` lista os nomes que os mecanismos repetem e que você ainda não
acompanha, e `marmalade why ID` mostra o que as páginas citadas pelos mecanismos têm e a sua não tem.

**E como fica a comparação de custo em uma escala maior?** A diferença diminui conforme o volume cresce. Com 1,000 perguntas por dia,
a conta de API é dinheiro de verdade. Todos os planos, o método e o que os rastreadores pagos entregam pelo preço e o Marmalade
não faz estão em [docs/compare.md](docs/compare.md).

**Dá para confiar nos números se as respostas da IA mudam a cada vez?** Leia-os junto com a faixa de ruído. Todo número de
visibilidade traz uma, e uma variação dentro dela é acaso.

Mais perguntas, inclusive sobre Windows: [docs/faq.md](docs/faq.md). Quando algo der errado:
[docs/troubleshooting.md](docs/troubleshooting.md).

## Documentação

| Comece aqui | Use de verdade | Referência |
| - | - | - |
| [Seus primeiros dez minutos](docs/quickstart.md) | [Um relatório no Slack, no Discord ou no Teams todo dia](docs/slack.md), [Agency Mode](docs/agencies.md) | [Todos os comandos](docs/commands.md), [autocompletar com Tab](docs/completion.md), [os guias da sua versão](docs/docs-command.md) |
| [De uma resposta a uma página](docs/next-steps.md) | [Rode em um agendamento](docs/schedule.md), [um gate de pull request](docs/gate.md), [uma vigia diária](docs/watch.md) | [Todas as chaves de configuração](docs/configuration.md) |
| [FAQ](docs/faq.md) e o [glossário](docs/glossary.md) | [Use pelo seu agente](docs/agent.md), [adicione ao seu agente](docs/install.md), [pelo Muse](docs/muse.md) | [Como os números são calculados](docs/scoring.md), [o benchmark](docs/benchmark.md) |
| [Solução de problemas](docs/troubleshooting.md) | [Quanto custam os rastreadores pagos](docs/compare.md), [outras ferramentas open source](docs/alternatives.md) | [Mecanismos e custos](docs/engines.md), [como é construído](docs/architecture.md), [quais pacotes a IA escolhe](docs/picks.md) |
| [Um exemplo de relatório real](examples/live-report/), [quem a IA cita](examples/who-gets-named/) | [IA no seu site](docs/traffic.md), [funcionou?](docs/impact.md), [um relatório clicável](docs/ui.md), [as correções no seu código](docs/fix.md) | [O roteiro para agentes de IA](AGENTS.md) |
| [Adicione um pacote de perguntas ou outra extensão](CONTRIBUTING.md) | [A auditoria do site e a nota de prontidão para IA](docs/audit.md), [quem você é, para um mecanismo](docs/identity.md), [gêmeos em Markdown](docs/twins.md) | [Os números de IA do Bing e do Google](docs/webmaster.md) |

## Até onde o Marmalade vai

O Marmalade entrega o plano, o briefing, as instruções para o seu agente, um primeiro rascunho quando você pede e a
conferência do rascunho. Você, um redator ou o seu agente termina a página, e o seu agente só abre um pull request
quando você mandar. O relatório é um arquivo que você abre, e o agendamento é o cron, o launchd, o Agendador de
Tarefas do Windows ou uma GitHub Action. O `marmalade fix` grava arquivos no repositório do seu site e para aí: não
faz commit, push nem deploy.

## Os arquivos de um projeto

`marmalade.toml` lista a sua marca, os concorrentes, os mecanismos e as perguntas; cada pergunta é uma entrada
`[[prompt]]`. `facts.md` guarda o que é verdade sobre o seu produto, para que uma resposta errada possa ser detectada. `marmalade.db`
guarda tudo o que foi perguntado e respondido, e `marmalade export` o grava em CSV. Qualquer chave que você adicionar, do Treg ou do seu
roteador, fica no `.env`.

[Início rápido](docs/quickstart.md) - [Solução de problemas](docs/troubleshooting.md) - [Changelog](CHANGELOG.md) - [Como contribuir](CONTRIBUTING.md) - [Segurança](SECURITY.md) - [Privacidade](PRIVACY.md) - Licença MIT.
