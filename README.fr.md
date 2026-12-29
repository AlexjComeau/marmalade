<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade : découvrez quelles marques l'IA recommande à vos acheteurs.">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;Français</p>

<p align="center"><sub>Ceci est une traduction. La version à jour est le <a href="README.md">README en anglais</a>.</sub></p>

<p align="center">Créé par <a href="https://github.com/AlexjComeau">Alex Comeau</a></p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="Licence MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 ou plus récent">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="Aucune dépendance">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="Réponses évaluées par Jev 1.14"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Marmalade sur Glama"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/demo/">Rapport de démonstration</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://alexjcomeau.github.io/marmalade/guides/">Guides</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">Documentation</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">Comparatif</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">Journal des modifications</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">Discussions</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## Arrêtez de payer des centaines de dollars pour l'AEO / GEO.

**Marmalade est un outil gratuit et open source de suivi de la visibilité dans l'IA : il pose à ChatGPT, Gemini,
Perplexity et quatre autres moteurs d'IA les questions de vos acheteurs, vous montre quelles marques ils recommandent,
et classe ce qu'il faut écrire ou corriger pour qu'ils vous nomment aussi.**

**Confiez-le à votre agent.** Collez une ligne dans Claude Code, Codex, Cursor ou tout agent de code :

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

Environ 15 minutes plus tard, pour $0, votre agent revient avec :

| | |
| - | - |
| **Un score de préparation à l'IA, avec les correctifs** | Jusqu'à 19 vérifications pour savoir si les robots d'IA peuvent atteindre et lire votre site, un score sur 100 avec sa place parmi des sites de startups, et un brouillon de chaque correctif qu'il sait rédiger, avec une liste de contrôle qui se termine par une seule pull request |
| **Une vérification d'identité** | Savoir si votre page d'accueil indique à un moteur quelle entreprise vous êtes, avec les sites qui portent le même nom que vous et le JSON-LD à coller |
| **Un brouillon de llms.txt** | L'index simple de vos pages clés que les agents lisent en premier, rédigé à partir de votre sitemap |
| **Des copies Markdown** | Une copie Markdown de chaque page, le texte que les robots d'IA lisent le plus facilement |
| **Un premier aperçu** | Dix questions de vos acheteurs, posées via l'agent de code que vous avez déjà, et un rapport sur les marques nommées |
| **Le plan** | Ce qu'il faut écrire ou corriger en premier, classé selon le nombre de réponses que chaque action touche |

Sans compte, sans carte bancaire et sans clé. Le premier aperçu nécessite Claude Code, Codex ou Gemini CLI, connecté
à votre compte sur votre machine. Il utilise le forfait que vous avez avec cet outil, et votre agent vous demande
donc votre accord avant de le lancer. Ses réponses viennent du propre modèle de l'agent, et peuvent différer de ce
qu'affiche l'application ChatGPT : le rapport les étiquette en conséquence. Un site qui n'affiche aucun texte avant
l'exécution de JavaScript reçoit d'abord ce correctif, puis ses copies Markdown. Ajoutez une clé quand vous voulez
les réponses des applications elles-mêmes. [AGENTS.md](AGENTS.md) est la marche à suivre que votre agent exécute,
étape par étape.

Vous dirigez une agence qui vend des prestations de recherche IA ? Collez plutôt ceci, et votre agent met en place
[Agency Mode](#agency-mode) avec vos premiers clients :

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

Comment l'installer dans Claude Code, du début à la fin (1:37) :

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

Pour l'AEO (optimisation pour les moteurs de réponse), c'est une alternative open source à Profound, Peec AI et Jam. Il
tourne sur votre machine et garde chaque réponse. Pour suivre les applications qu'utilisent les acheteurs, vous ne payez
que les appels d'API : environ **$4.80 par mois** pour 50 questions sur six moteurs chaque semaine. L'offre d'entrée de
Jam affiche le même suivi à $144 par mois ([tous les forfaits comparés](docs/compare.md)).

<p align="center">
  <img src="docs/demo.gif" width="800" alt="Une commande crée un projet d'exemple, puis le rapport s'ouvre : des scores, une courbe de tendance et un classement">
</p>

Pour voir le résultat avant d'installer : [le rapport de démonstration](https://alexjcomeau.github.io/marmalade/demo/), ou
[un vrai rapport sur PostHog](https://alexjcomeau.github.io/marmalade/posthog/) ([ses fichiers](examples/live-report/)),
qui a rassemblé 118 réponses de cinq moteurs pour 20 cents. Il y a aussi des cartes montrant
[qui l'IA nomme](examples/who-gets-named/) pour l'analytique produit, les CRM et l'emailing.

## Pour commencer

Pour le lancer vous-même, installez-le depuis un terminal :

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

Vous découvrez pipx ? [Installez-le d'abord](https://pipx.pypa.io). Avec uv à la place : `uv tool install marmalade-ai`. Mettez à jour plus tard avec `pipx upgrade marmalade-ai`, et
désinstallez avec `pipx uninstall marmalade-ai`. Les notes pour Windows sont dans la [FAQ](docs/faq.md). Pas de terminal ?
[Le dépôt modèle](https://github.com/AlexjComeau/marmalade-template) exécute Marmalade chaque semaine sur les machines de GitHub, qui se configure
depuis votre navigateur, et [le dépôt modèle pour agences](https://github.com/AlexjComeau/marmalade-agency-template) fait de même pour chaque client.

Complétion par tabulation pour bash, zsh et fish : [docs/completion.md](docs/completion.md). `marmalade docs`
affiche les guides livrés avec la version que vous avez installée, pour vous ou pour votre agent :
[docs/docs-command.md](docs/docs-command.md).

1. **Notez votre site, gratuitement.** `marmalade audit yoursite.com` effectue jusqu'à 19 vérifications pour savoir
   si les robots d'IA peuvent lire votre site, donne un score sur 100 et indique quelle part d'un ensemble de sites
   de startups a un score plus bas ([quels sites](docs/benchmark.md)). Ajoutez `--kit fixes` et la commande écrit
   dans un seul dossier un brouillon de chaque correctif qu'elle sait produire, avec une liste de contrôle qui se
   termine par une seule pull request. Ajoutez `--all` pour lire jusqu'à 500 pages de votre sitemap (`--pages` porte
   cette limite à 5 000) et nommer celles que les robots d'IA ne peuvent ni lire ni utiliser, `--vs rival.com` pour
   placer votre site à côté de quatre autres au plus, vérification par vérification, ou `--html` pour écrire l'audit
   sous la forme d'une page à transmettre ([l'audit](docs/audit.md)). Aucune clé ni aucun projet n'est nécessaire.
   `marmalade gate` lance la même vérification sur chaque pull request et fait échouer celles qui dégradent le
   résultat ([le contrôle](docs/gate.md)).
2. **Choisissez comment Marmalade interroge.** Il n'y a pas de compte Marmalade, et vous pouvez combiner les trois
   dans un même projet.

   | | Qui répond | Ce que ça coûte |
   | - | - | - |
   | **Votre agent de code** : Claude Code, Codex ou Gemini CLI | le propre modèle de l'agent, d'après ce qu'il sait | rien de plus que votre forfait, pas de clé |
   | **Votre clé de routeur** : OpenRouter ou la vôtre | n'importe quel modèle par API | les prix de votre routeur |
   | **Une clé [Treg](https://treg.to)** | les applications qu'utilisent les acheteurs : ChatGPT, Gemini, Perplexity, Google AI Mode et AI Overviews, Copilot, Claude | par réponse, la plupart à moins d'un cent |

   Les réponses d'un agent de code ne sont pas celles de l'application ChatGPT, le rapport les présente donc à part.
   Seule une clé Treg atteint les applications elles-mêmes ([ce que mesure chaque voie](docs/own-key.md)). Vous pouvez
   aussi poser les questions vous-même, gratuitement : `marmalade paste` écrit les questions de la semaine dans un
   fichier, vous posez chacune à ChatGPT, Gemini ou Google et recollez les réponses, puis `marmalade paste --import FILE`
   les enregistre comme celles d'un scan.
3. **Configurez et jetez un premier coup d'œil.** `marmalade start yoursite.com` repère ce que vous avez. Avec
   Claude Code, Codex ou Gemini CLI connecté et sans clé, il propose d'utiliser l'agent (`--engine claude_code`, `codex` ou `gemini_cli` le choisit sans demander) ; avec une clé Treg, il la
   demande en masquant la saisie et l'enregistre dans le fichier `.env` du projet. Une fois votre accord donné,
   il rédige une première liste de vos concurrents et environ 25 questions à partir de votre page d'accueil. Il propose ensuite un
   premier aperçu : 10 questions posées à votre agent, ou, avec une clé, sur ChatGPT, Google AI Overviews et
   Perplexity pour environ 5 cents. Il demande votre accord avant chaque étape payante, et il ouvre votre rapport à la fin.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="marmalade start sans clé Treg et avec Claude Code sur la machine : il propose Claude Code, rédige avec lui 5 concurrents et 25 questions, pose 10 questions avec votre propre forfait, sans frais Treg, et écrit votre rapport. Codex et Gemini CLI fonctionnent de la même façon.">
  </picture>
</p>

4. **Relisez le brouillon, puis scannez tout.** `start` crée un dossier de projet, `marmalade-yoursite-com`. Lisez
   son `marmalade.toml`, le fichier qui liste votre marque, vos concurrents et vos questions. Corrigez les
   concurrents mal identifiés, et supprimez les questions qu'aucun acheteur ne poserait. Ensuite :

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` affiche d'abord son prix et s'arrête à `max_cost` dans marmalade.toml. `marmalade schedule` le programme : une ligne
   cron, une tâche launchd de macOS, une tâche planifiée Windows, ou un [workflow GitHub Actions](examples/scheduled-scan/marmalade.yml)
   qui tourne même quand votre ordinateur est éteint. Ajoutez un webhook Slack, Discord ou Teams à `.env` et chaque exécution
   y publie les chiffres clés ([deux minutes de configuration](docs/slack.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="Les cinq étapes et leurs commandes : configurer (init, doctor), scanner (scan), lire (report, changes), corriger (plan, why, verify), répéter (run, schedule, slack).">
  </picture>
</p>

Pas encore de clé ? `marmalade demo --open` crée un projet fictif et ouvre son rapport. Dans un projet, un simple
`marmalade` vous indique où vous en êtes et quoi lancer ensuite. [Vos dix premières minutes](docs/quickstart.md)
propose un parcours court pour un éditeur de logiciels, un commerce local, une agence et un projet open source. Le
vocabulaire propre au produit, comme premier aperçu, le plan et brief, est défini dans le [glossaire](docs/glossary.md).

## Fonctionnement

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="Vos questions sont posées de l'une de trois façons : un agent de code que vous avez déjà, sans clé ; une clé Treg, pour les applications qu'utilisent les acheteurs comme ChatGPT, Gemini et Google ; ou votre propre clé de routeur, pour n'importe quel modèle par API. Chaque réponse est stockée sur votre machine. À partir des réponses, vous obtenez le rapport, le plan et un serveur MCP pour votre agent.">
  </picture>
</p>

Marmalade pose chaque question de la façon que vous avez choisie et stocke la réponse complète sur votre machine.
Tout le reste, des scores au plan, se déduit de ces réponses stockées, et le rapport indique de quelle façon chaque
réponse a été obtenue : Application, API ou Agent de code.

Avec une clé Treg ou OpenRouter, chaque réponse est évaluée une seule fois par [Jev](docs/judging.md), un modèle de
décision créé par TypeSafe, pour environ $0.0001 la réponse. Jev décide quelles marques une réponse désigne vraiment,
afin qu'un mot courant, ou une autre entreprise portant votre nom, ne soit pas compté comme s'il s'agissait de vous. Il évalue aussi
comment la réponse présente chaque marque, laquelle elle recommande, et si ses informations sur vous sont exactes. Jev renvoie des
étiquettes et des probabilités, jamais un texte de sa composition, et la version du modèle est stockée avec
l'évaluation ([ce qu'on demande à Jev, mot pour mot](docs/judging.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start lit votre site en un seul appel, pour moins d'un centime, et rédige 5 thèmes de 5 formulations chacun. Un thème, agency crm, ouvert : une formulation qui nomme votre niche, un cas précis, une formulation « best », une formulation façon chat et une question pratique. Aucune question ne nomme ni vous ni un concurrent.">
  </picture>
</p>

## Ce que vous obtenez

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="Le rapport marmalade sur des données de démonstration : un résumé en une phrase, les trois premières actions, la visibilité, la part de citations, la position moyenne, une courbe de tendance et un classement">
  </picture>
</p>

### Trois chiffres

| Chiffre | Signification |
| - | - |
| Visibilité | La part des réponses qui vous nomment |
| Part de citations | La part des réponses qui renvoient vers votre site |
| Position moyenne | Votre rang parmi les marques suivies, quand vous êtes nommé |

Une visibilité de 40 % veut dire que 40 réponses comptées sur 100 vous ont nommé. Les réponses varient d'un scan à
l'autre, donc chaque chiffre s'accompagne d'une marge de bruit, et un écart plus petit que cette marge est signalé « dans le bruit ».
Les questions qui vous nomment ou nomment un concurrent sont posées mais exclues des scores, de sorte que les chiffres
viennent de questions où n'importe quelle marque peut l'emporter. Chaque chiffre se calcule à partir de réponses comme celle-ci
([le détail du calcul](docs/scoring.md)) :

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="Une réponse d'IA fictive à « best crm for a small agency » qui nomme trois marques dont Lumen en deuxième, cite un lien sur le propre site de Lumen et évalue le ton, avec la façon dont elle s'ajoute à la Visibilité, à la Part de citations et à la Position moyenne.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="Une visibilité de 43 % sur 118 réponses a une marge de plus ou moins 9 points, de 34 % à 52 %. Au scan suivant, passer à 47 % reste dans le bruit, passer à 58 % est un vrai changement. Avec plus de réponses, la marge se resserre : plus ou moins 19 points pour 25 réponses, 9 pour 118 et 6 pour 300.">
  </picture>
</p>

### Qui est nommé, et comment

- **Un classement** face aux concurrents que vous choisissez, avec la part de voix de chaque marque, une courbe de tendance
  et des ventilations par moteur, par thème, par question, par intention d'achat, par profil de celui qui demande et par audience.
- **Une carte des concurrents dès le premier rapport.** Elle montre qui les réponses nomment dans chaque thème, y compris
  des noms que vous ne suivez pas encore. `marmalade discover` liste ces noms, et `marmalade add-competitor` en suit un
  en relisant les réponses que vous avez déjà, donc rien n'est redemandé.
- **Comment l'IA vous décrit.** La phrase la plus récente que chaque moteur a écrite sur vous, côte à côte, avec le ton
  de chaque mention. Les réponses qui vous nomment sont comparées à votre `facts.md`, et un prix erroné, une offre
  erronée ou la description d'un autre produit est signalé.
- **Votre niche et le reste.** Renseignez `niche`, ou laissez Marmalade la repérer dans vos questions, et le rapport sépare
  vos chiffres entre les questions qui la nomment et les autres.
- **Ce que les réponses de l'IA installent.** Si vous publiez un paquet, `marmalade picks` liste les paquets que vos
  réponses stockées installent ou importent, les agents de code en premier. Déclarez les vôtres sous `packages` dans
  marmalade.toml et la commande montre aussi ce qui a été choisi quand ce n'était pas le vôtre
  ([comment](docs/picks.md)). Gratuit.
- **Les réponses elles-mêmes.** Ouvrez n'importe quelle question dans le rapport pour lire ce que chaque moteur a dit, avec chaque
  marque suivie mise en évidence, et les pages citées, regroupées par type : votre site, sites concurrents, sites d'avis,
  communauté et docs.

### Quoi corriger

`marmalade analyse` transforme les réponses en plan : des actions de cinq types, classées par priorité.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="Cinq choses que les réponses peuvent montrer mènent chacune à un type d'action (Écrire une page, Corriger une page, Réglages du site, Se faire référencer, Participer à une discussion). Le plan les classe selon la part des réponses concernées, en commençant par les robots d'IA refusés.">
  </picture>
</p>

Chaque action indique combien de réponses la justifient et s'accompagne d'instructions que vous pouvez donner à
votre propre agent d'IA. `marmalade next` indique ce qu'il vaut la peine de faire maintenant. `marmalade brief ID`
écrit un brief de page à partir des réponses et des pages que les moteurs citent : qui est nommé à votre place, ce
que ces pages ont et que la vôtre n'a pas, une trame, et les faits que vous pouvez utiliser. Votre agent ou une
personne rédige la page, ou `marmalade draft ID` en écrit un premier brouillon à partir du brief et de vos faits,
par Treg ou par un agent de code sur votre machine. Pour une action qui demande à un site de vous référencer, ou de
corriger ce qu'il dit de vous, `marmalade draft ID` rédige à la place l'e-mail à envoyer : c'est gratuit, et rien
n'est envoyé. La vérification du brouillon, `marmalade check draft.md --for ID`, confronte tout brouillon au brief
et liste tout chiffre qui ne figure pas dans votre fichier de faits.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="La boucle : scanner, décider avec marmalade next, obtenir un brief, votre agent écrit la page, vérifier le brouillon, contrôler au scan suivant.">
  </picture>
</p>

`marmalade why ID` lit les pages que les moteurs citent pour une question et liste en quoi elles diffèrent de la
vôtre, par exemple un tableau comparatif, une FAQ, des prix, une date ou des données structurées. Il montre ce que ces pages ont ;
il ne peut pas dire pourquoi un moteur les a choisies. Quand la page est en ligne, marquez-la avec
`marmalade action ID --status shipped --url https://...`, continuez à scanner, et `marmalade verify` vous dit
si les réponses ont bougé ou si la nouvelle page a été citée. La boucle complète, étape par étape :
[docs/next-steps.md](docs/next-steps.md).

### Alertes, données et compléments

- **Alertes.** Une question perdue sur trois moteurs, un fait erroné ou un moteur en panne figurent en tête du rapport,
  du résumé et du message Slack, Discord ou Teams. `marmalade changes` affiche ce qui a bougé depuis le dernier scan.
- **Ce que les réponses stockées disent déjà.** Le rapport montre aussi l'évolution dans le temps de la part des
  mentions favorables de chaque marque, les questions presque acquises (votre site cité sans vous nommer, ou un
  concurrent cité à peine plus souvent que vous), d'où chaque moteur tire ses réponses par type de site, les pages
  tierces sur lesquelles les moteurs s'appuient et les marques nommées aux côtés de ces pages, et, depuis le dernier scan, celles de
  vos pages que moins de réponses citent et les pages de concurrents citées pour la première fois. Tout cela à partir des
  réponses que vous avez déjà, sans rien redemander.
- **Un brouillon de llms.txt.** `marmalade llms-txt yoursite.com` écrit l'index simple de vos pages clés que les
  agents d'IA lisent en premier, à partir de votre sitemap et du titre et de la description de chaque page. C'est
  gratuit, sans projet à créer, et c'est un brouillon à relire avant de le publier.
- **Qui vous êtes, pour un moteur.** `marmalade identity yoursite.com` vérifie que votre page d'accueil dit quelle
  entreprise vous êtes : données structurées, liens vers vos autres profils, un seul nom partout. La commande liste les
  sites qui portent le même nom que vous, et qu'un moteur peut confondre avec le vôtre, et rédige le JSON-LD à coller.
  Gratuit, sans projet à créer ([détails](docs/identity.md)).
- **Copies Markdown.** `marmalade twins --from dist` écrit une copie Markdown brute de chaque page à côté d'elle
  (`/pricing.md` pour `/pricing`), le texte que les robots et les agents d'IA lisent le plus facilement. La commande
  marche aussi depuis un site en ligne, affiche la configuration pour Netlify, Cloudflare, Vercel, Next.js, nginx ou
  GitHub Pages, et vérifie que GPTBot les reçoit ([détails](docs/twins.md)).
- **Un robots.txt qui laisse entrer les robots de réponse.** `marmalade robots yoursite.com` rédige votre robots.txt
  avec la plus petite modification qui permet aux robots qui répondent aux questions de lire le site. Toutes les règles
  que vous avez écrites pour les autres robots d'exploration restent, et c'est à vous de décider s'il faut bloquer ceux
  qui ne font que collecter des données d'entraînement. Gratuit, sans projet à créer.
- **Les correctifs, dans le code de votre site.** `marmalade fix yoursite.com --dry-run` montre ce qu'il écrirait
  dans le dépôt de votre site : robots.txt, llms.txt, llms-full.txt, la clé IndexNow, le JSON-LD d'identité et la
  vérification des pull requests, chacun seulement là où rien dans votre configuration ne met son emplacement en doute. Sans `--dry-run`, il les écrit
  sur une nouvelle branche git. Il ne fait jamais de commit ni de push, et `marmalade fix --undo` annule la dernière
  exécution ([comment](docs/fix.md)). Gratuit.
- **Une veille sur votre site.** `marmalade watch yoursite.com` lance l'audit gratuit et dit ce qui a changé depuis
  son dernier passage : une vérification qui échoue désormais ou qui s'est aggravée, ou une qui réussit à nouveau.
  `--cron`, `--launchd`, `--windows` ou `--github` affichent ou écrivent une planification quotidienne, et les
  alertes arrivent sur le webhook Slack, Discord ou Teams que vous avez configuré ([comment](docs/watch.md)).
- **Plusieurs sites à la fois.** `marmalade audit --batch sites.txt --csv scores.csv` note chaque site d'un fichier et
  écrit une ligne pour chacun. `marmalade indexnow` signale à Bing, et aux moteurs qui lisent IndexNow, qu'une page est
  nouvelle ou a changé ([les deux sont dans le guide de l'audit](docs/audit.md)).
- **Ce que disent Bing et Google.** `marmalade webmaster` lit les exports que vous téléchargez depuis le rapport AI
  Performance de Bing Webmaster Tools et le rapport sur l'IA générative de la Search Console : citations, recherches
  lancées par l'IA, impressions dans les réponses d'IA. Chaque page est placée à côté de vos réponses suivies, et les
  recherches Bing que vous ne suivez pas sont accompagnées de la commande pour les ajouter ([comment](docs/webmaster.md)).
- **Demande.** `marmalade volume` estime la fréquence à laquelle les gens interrogent les outils d'IA sur chaque thème et chaque
  marque que vous suivez, pour environ un cent. Les thèmes les plus demandés font monter leurs actions dans le plan.
- **Robots d'IA sur votre site.** `marmalade traffic access.log` lit vos propres journaux serveur : quels robots
  d'IA lisent quelles pages, où ils rencontrent des erreurs, et combien de personnes sont arrivées depuis des
  réponses d'IA. Si vous n'avez pas de journaux sous la main, donnez-lui le fichier CSV des sources ou des sites
  référents de Google Analytics 4, Plausible, Fathom, Matomo ou Simple Analytics. C'est gratuit, et rien de vos
  journaux n'est envoyé nulle part ([comment obtenir les journaux](docs/traffic.md)).
- **La preuve que le travail a payé.** `marmalade proof` liste chaque page que vous avez publiée, avec la visibilité sur
  ses questions avant publication et depuis, et une citation des réponses d'alors et d'aujourd'hui. Le rapport l'affiche près du début,
  et montre où l'IA vous nomme, question par moteur, sous forme de carte de chaleur.
- **Les rivaux et les sites qui les font gagner.** `marmalade rivals` montre les questions que chaque concurrent domine
  et les pages qui les remportent. `marmalade outreach` liste les sites tiers que les réponses citent, à quelle fréquence
  ils vous nomment, et l'action à mener pour chacun.
- **Des cartes à partager.** `marmalade card` dessine une image « qui l'IA nomme » à partir de vos réponses, avec votre
  marque en orange. `--wins` en crée une pour chaque question sur laquelle un moteur vous a nommé au dernier scan et pas
  au précédent, et `--animate` un graphique de votre part qui évolue scan après scan (MP4 et GIF avec Chrome et ffmpeg).
  Gratuit.
- **Un badge pour votre README.** `marmalade badge` écrit un badge qui indique dans combien de réponses de l'IA
  vous êtes nommé, et le scan planifié le tient à jour. `marmalade audit yoursite.com --badge` en affiche un avec
  votre score de préparation à l'IA. Les deux sont gratuits.
- **Des agents de code et des modèles de routeur comme moteurs.** Ajoutez `claude_code`, `codex` ou `gemini_cli` à
  `engines` et les mêmes questions vont à cet agent sur votre machine, si bien qu'un outil pour développeurs peut savoir
  si les agents de code le recommandent. Ajoutez `api:` et le nom d'un modèle, et elles vont à ce modèle avec votre propre clé
  de routeur. Le rapport liste les deux à part des réponses des applications ([comment faire](docs/own-key.md)).
- **Un rapport cliquable.** `marmalade ui` ouvre le rapport comme une page sur votre propre ordinateur : changez le statut
  d'une action, ajoutez une question ou un concurrent, mettez le plan à jour et lancez la vérification du site, le tout
  gratuitement. Les scans et les brouillons restent dans le terminal avec leur prix ([comment](docs/ui.md)).
- **Vos données en fichiers.** `marmalade export` écrit les chiffres, le plan et chaque réponse stockée en CSV, et
  `marmalade report --md` écrit une version courte en Markdown pour une pull request ou un wiki.
- **Plusieurs clients.** [Agency Mode](#agency-mode) gère tout un portefeuille de clients depuis un seul dossier. Sans
  lui, `marmalade overview` lit le dossier de projet de chaque client et écrit une seule page pour l'ensemble.
- **Un rapport que vous pouvez filtrer.** Le tableau des questions se filtre par thème, persona et moteur,
  et un champ de recherche trouve un mot dans les questions et dans les réponses en dessous.
- **Le rapport dans votre langue.** Ses libellés et ses phrases existent aussi en français, espagnol, allemand,
  portugais, japonais et chinois, selon `language` dans marmalade.toml ou `[report] language`.
- **Plusieurs pays dans un projet.** Donnez à une question son propre `country` (et `language`) et elle est posée
  comme le ferait un acheteur de ce pays ; le rapport sépare les chiffres par pays et le tableau des questions filtre par pays.
  Les mêmes mots dans deux pays font deux questions.
- **Vos questions existantes.** `marmalade add-prompt --from export.csv` importe une liste depuis un autre outil de suivi
  ou un tableur. `marmalade suggest --from calls.txt` confie vos notes d'appels commerciaux ou vos tickets de support à
  votre agent, qui en tire les questions de vos acheteurs, dans leurs propres mots.

## Agency Mode

Gérez une activité de recherche IA pour vos clients depuis un seul dossier. Collez dans votre agent de code la ligne
pour les agences donnée en haut de cette page, ou lancez `marmalade agency setup` vous-même : la commande demande le
nom de votre agence, ses coordonnées, sa couleur, son logo et vos premiers clients, les prépare, propose un premier scan
et ouvre HQ. `marmalade agency init` crée seulement l'espace de travail ; `agency add` configure chaque client à partir
de sa page d'accueil (un site, ou un CSV de votre portefeuille) ; `agency pitch prospect.com` produit un état des lieux
d'une seule page pour un rendez-vous commercial : à quelle fréquence l'IA nomme le prospect, qui elle nomme à sa place, et
les trois chantiers qui changeraient la donne. `agency run` scanne chaque client actif dans les plafonds de dépense,
mensuels et par client, que vous fixez, et demande avant de dépenser. Les rapports clients portent votre logo, votre
couleur et vos coordonnées, et s'impriment en PDF ; avec `whitelabel = true`, la mention « Made with Marmalade »
disparaît aussi. `agency schedule` lance chaque client tous les lundis dans vos plafonds et publie le résumé de HQ sur
votre Slack, Discord ou Teams. `agency monthly` écrit le rapport mensuel de deux pages de chaque client, `agency portal`
une page par client à une adresse non répertoriée, `agency deck` transforme un pitch en six diapositives, et
`agency prospects "dentist" --city Austin` liste les entreprises que l'IA oublie dans une catégorie : vos pistes
commerciales. Pas de terminal ? [Le dépôt modèle pour
agences](https://github.com/AlexjComeau/marmalade-agency-template) fait tout tourner sur les machines de GitHub,
configuré depuis le navigateur.

`agency hq` génère HQ, le tableau de bord de l'agence pour le lundi matin : la visibilité dans le temps pour tous les
clients, chaque client face à son principal rival, les clients qui ont besoin de vous, les urgences d'abord, avec la
règle qui a placé chacun là (une vraie baisse, un fait erroné, un scan trop ancien, rien de publié, un renouvellement
qui approche sans progression), la couverture sur chaque moteur, les renouvellements, le budget, le portefeuille et
ses tendances, et le tableau de travail : les tâches de chaque client par étape, avec la charge de chaque responsable.
`marmalade agency demo --open` crée une agence fictive de 8 clients, gratuitement.
[Le guide](docs/agencies.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/agency-hq-dark.png">
    <img src="docs/agency-hq-light.png" width="900" alt="HQ pour une agence de démonstration : les chiffres clés, la visibilité dans le temps pour chaque client, chaque client face à son principal rival, et les clients qui demandent de l'attention">
  </picture>
</p>

## L'utiliser depuis votre agent

`marmalade init` connecte vos agents d'IA au moment où il configure un projet. Il écrit les réglages MCP que Claude
Code, Cursor et VS Code lisent à l'ouverture du dossier (MCP est la méthode standard qui permet à un agent d'appeler
un outil), et un `AGENTS.md` qui indique à tout agent quelles commandes coûtent de l'argent. `marmalade connect` fait
la même chose pour un projet existant, et `marmalade connect --client NAME` écrit les réglages pour Codex, Gemini CLI,
Zed et d'autres agents ([docs/install.md](docs/install.md)). Chaque commande dont un agent a besoin affiche du JSON
avec `--json`. Le serveur propose aussi les routines du plugin sous forme de prompts MCP, et le rapport, le plan et
les faits sous forme de ressources ; `marmalade schema` décrit chaque commande pour un agent dans un seul document
JSON. Pour un autre client MCP, ajoutez le serveur vous-même :

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

Le serveur figure dans le [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) officiel sous le nom `io.github.AlexjComeau/marmalade`, et sur [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade).

Le plugin ajoute les mêmes outils plus sept commandes : `/marmalade:setup`, `/marmalade:site-check` (les vérifications
gratuites de votre site), `/marmalade:report`, `/marmalade:next-action`, `/marmalade:build-page`, et pour les agences
`/marmalade:monday` et `/marmalade:pitch`. Chacune exige que Marmalade soit d'abord installé.

| Agent | Installation |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`, puis `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`, puis installez Marmalade depuis `/plugins` |
| Cursor | Copiez le dossier [plugin](plugin/) dans `~/.cursor/plugins/local/marmalade`, puis lancez Developer: Reload Window. Le bouton ci-dessous ajoute seulement le serveur MCP. |
| Autres agents | `npx skills add AlexjComeau/marmalade` installe les sept skills ci-dessous (Node.js 22.20 ou plus récent est requis) |
| Tout autre agent, le serveur MCP seul | `marmalade connect --list`, puis `marmalade connect --client NAME` dans votre projet |
| Liens d'installation | [VS Code, Kiro, Cursor, LM Studio et Goose](docs/install.md#install-links) : un lien ajoute le serveur MCP, puis vous indiquez le dossier de votre projet |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="Ajouter le serveur MCP de Marmalade à Cursor" height="32"></a>

### Skills pour votre agent

| Skill | Ce que votre agent peut faire avec |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | Configurer le suivi, chiffrer un premier scan, le lancer avec votre accord, lire le rapport |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | Vérifier si les robots d'IA peuvent lire votre site, et corriger ce qui les bloque. Gratuit |
| [ai-identity-check](plugin/skills/ai-identity-check/SKILL.md) | Vérifier que votre page d'accueil dit quelle entreprise vous êtes, et rédiger le JSON-LD. Gratuit |
| [ai-markdown-twins](plugin/skills/ai-markdown-twins/SKILL.md) | Vérifier ou écrire une copie Markdown de chaque page pour les robots d'IA. Gratuit |
| [ai-webmaster-reports](plugin/skills/ai-webmaster-reports/SKILL.md) | Lire les chiffres IA de Bing et de Google eux-mêmes, depuis les exports que vous téléchargez. Gratuit |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | Lire, depuis vos journaux, quels robots d'IA passent et qui arrive depuis des réponses d'IA. Gratuit |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | Transformer une question perdue en brief, en page et en brouillon vérifié |

Pas de Node.js 22 ? Copiez les dossiers de [plugin/skills](plugin/skills/) dans le dossier de skills de votre agent, par
exemple `.claude/skills/` dans votre projet pour Claude Code.

Les outils configurent un projet, lisent les réponses stockées, exploitent le plan, écrivent des briefs et vérifient
des brouillons. Ils peuvent aussi lancer l'audit du site, comparer votre site à ceux de vos concurrents, dire ce qui
a changé depuis le dernier `marmalade watch` et montrer ce que `marmalade fix` écrirait, sans l'écrire. Les
vérifications du site fonctionnent dans n'importe quel dossier, sans projet, et `start_project` crée un projet pour
un agent qui n'a pas de terminal. `/marmalade:build-page` écrit la page, et ne la propose en pull request que si
vous le demandez. Les réponses sont dimensionnées pour un modèle, les longues listes arrivant page par page, et
aucun outil MCP ne dépense d'argent. Une commande payante arrive à votre agent marquée comme payante, et l'agent
ne la lance qu'après vous avoir indiqué le prix et avoir obtenu votre accord. `get_report` donne à votre agent les
chiffres du rapport et le chemin de la page qu'il a écrite : l'agent peut ainsi vous dire où se trouve le rapport,
ou l'ouvrir pour vous. Configuration pour les autres clients et liste complète des outils :
[docs/agent.md](docs/agent.md).

## Combien ça coûte

Un agent de code ne coûte rien de plus que le forfait que vous avez avec lui. Pour les applications qu'utilisent les
acheteurs, vous payez Treg pour les appels, et rien d'autre. Voici les estimations par réponse qu'utilisent la
vérification de la configuration (`marmalade doctor`) et `--dry-run` :

| Moteur | Par réponse |
| - | - |
| Google AI Mode, Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

Cinquante questions sur les six premiers moteurs font 300 réponses, environ $1.12 par scan. Avec un scan par semaine, cela fait environ $4.80
par mois ; avec un scan par jour, environ $34. Claude est désactivé par défaut, parce qu'une réponse de Claude coûte plus cher que les six autres
moteurs réunis. Treg indique le coût réel de chaque appel, et Marmalade le stocke avec chaque réponse.
`max_cost` dans `marmalade.toml` plafonne un scan : un appel ne démarre que si son estimation rentre encore sous le plafond.
Les prix mesurés, d'après de vrais appels du 26 novembre 2026, et l'outil Treg de chaque moteur sont dans
[docs/engines.md](docs/engines.md).

Cinq commandes peuvent dépenser de l'argent, et chacune indique ce qu'elle coûte, et qui facture, avant d'appeler quoi que ce soit :

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan, run, volume, init --site et draft peuvent coûter de l'argent et indiquent d'abord ce qu'elles coûtent, et qui facture. Un agent de code ne coûte aucun argent Treg : il tourne sur votre propre forfait. Toutes les autres commandes et tous les outils MCP sont gratuits, et max_cost plafonne chaque scan.">
  </picture>
</p>

Claude est le moteur que les outils de suivi payants facturent le plus cher. Jam le vend en option. À chaque volume que
son calculateur affichait le 26 novembre 2026, toute la facture de Marmalade pour les sept moteurs coûtait moins que cette option
à elle seule :

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="Coût mensuel pour poser chaque question un jour sur deux sur sept moteurs. 50 questions : Jam $282, Marmalade $66. 200 questions : Jam $591, Marmalade $262. 400 questions : Jam $1 003, Marmalade $525. Dans chaque cas, toute la facture de Marmalade est inférieure à la seule option Claude de Jam.">
  </picture>
</p>

## Face aux outils hébergés

Voici ce que Jam, Peec AI, OtterlyAI et Profound affichent sur leurs propres sites, relevé le 26 novembre 2026, comparé
à Marmalade. Le détail de chaque forfait et de chaque fonction, produit par produit, se trouve dans [docs/compare.md](docs/compare.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="Le même suivi, par mois : Jam Starting out $144 contre environ $4.80 avec Marmalade ; Peec AI Starter $95 contre environ $7.40 ; OtterlyAI Standard 189 € contre environ $26. Prix relevés le 26 novembre 2026.">
  </picture>
</p>

| | Marmalade | Les outils hébergés |
| - | - | - |
| Prix | Les appels d'API : environ $4.80 par mois pour 50 questions par semaine sur six moteurs | Un abonnement : de €29 à $974 par mois sur les forfaits affichés, ou sur devis |
| Vos données | Chaque réponse, en entier, dans un seul fichier SQLite sur votre machine | Dans leur cloud |
| Claude | Au prix coûtant, environ 6.5 cents par réponse | Une option payante, des crédits triplés, ou réservé à l'offre Enterprise |
| Robots d'IA sur votre site | Depuis vos propres journaux serveur, gratuit | Inclus chez Peec AI, OtterlyAI et Profound |
| Demande pour un thème | Volume de recherche IA, environ un cent par actualisation | Inclus chez Peec AI et Profound |
| Travail sur les pages | Un brief, un premier brouillon si vous le demandez, une vérification du brouillon, et votre agent ouvre la pull request | Jam et Profound rédigent des pages pour vous |
| Agents | Serveur MCP, sept skills d'agent, plugins Claude Code, Codex et Cursor, sortie `--json`, AGENTS.md | MCP chez les quatre |
| Comptes d'équipe, achats par IA | Non proposé | Comptes chez les quatre ; achats chez Peec AI et Profound |
| Code source | Open source, MIT | Fermé |

## Autres outils open source

Marmalade n'est pas le seul moyen gratuit de voir ce que l'IA dit de vous.

Trois autres outils de suivi que vous pouvez héberger vous-même :

- **[Elmo](https://github.com/elmohq/elmo)** (MIT) : une application web qui pose chaque question plusieurs fois par
  jour et stocke chaque réponse dans PostgreSQL. Un service de scraping lit les applications ChatGPT, Gemini et Google.
- **[Limelit Open](https://github.com/limelit-co/open)** (Apache-2.0) : un seul programme avec un tableau de bord, un
  serveur MCP et un fichier SQLite. Il démarre avec une clé d'API, et des scrapers ajoutent Copilot et les réponses IA de
  Google.
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)** (MIT) : un tableau de bord, une ligne de
  commande et un serveur MCP pour ChatGPT, Gemini, Google AI Mode et Perplexity, collectés via Bright Data. Les résultats
  restent dans votre navigateur par défaut.

D'autres outils de suivi, et des outils gratuits côté site, sont dans [docs/alternatives.md](docs/alternatives.md).

## Pourquoi je l'ai créé

Je suis ingénieur go-to-market. Depuis des mois, chaque semaine, je pose à tous les grands moteurs d'IA
(ChatGPT, Claude, Gemini, Perplexity, Copilot et l'IA de Google) les questions qu'un acheteur poserait, pour
voir qui ils nomment, quelles pages ils citent et d'où vient le trafic issu de la recherche IA. Chaque série
m'a appris quelque chose, et j'ai sans cesse amélioré la méthode : de meilleures questions, un test plus
strict de ce qui compte comme une mention, et un ordre plus clair de ce qu'il faut corriger en premier.

Pendant ces mêmes mois, de plus en plus d'entreprises ont commencé à vendre cela comme un service, et à mon
avis la plupart pratiquent des prix hors de portée d'une jeune entreprise. Pourtant, le travail de fond se
résume à une série d'appels d'API, et pour une petite configuration ils coûtent quelques dollars par mois,
comme le montre le tableau ci-dessus. J'ai donc conçu Marmalade pour qu'il coûte exactement cela. Il tourne
sur votre machine, garde chaque réponse dans un fichier que vous pouvez ouvrir, et transforme les réponses en
une liste courte et classée de ce qu'il faut corriger. Je l'ai fait pour les équipes qui ne peuvent pas
justifier un service d'AEO coûteux, mais qui veulent quand même bien faire ce travail. Il est gratuit et open
source, et vous ne payez que les appels d'API.

Si vous construisez aussi des systèmes de croissance, j'aimerais savoir ce que vous suivez. Vous me trouverez sur
[GitHub](https://github.com/AlexjComeau).

## Ce qui quitte votre machine

Marmalade n'a pas de serveur à lui, pas de compte et pas de télémétrie. La destination de vos questions dépend de la façon
dont vous interrogez :

- Un agent de code sur votre machine les envoie à son éditeur (Anthropic, OpenAI ou Google), sur votre propre
  compte avec cet agent. Aucune clé de Marmalade ne part avec.
- Avec une clé Treg, vos questions, votre pays et votre langue vont à Treg, qui les transmet à chaque moteur.
- L'évaluation envoie la question, la réponse, les noms de marques et votre fichier de faits à Jev, par Treg.
- `init --site` lit votre page d'accueil, `volume` envoie vos thèmes et vos noms de marques, et Slack, Discord ou Teams
  reçoit un message seulement si vous définissez un webhook.
- `draft` envoie le brief de la page et votre fichier de faits à Claude par Treg, ou à un agent de code sur votre
  machine, seulement
  quand vous le lancez.
- Un moteur que vous nommez `api:MODEL` est interrogé via votre propre routeur, avec votre clé : ses questions vont
  à ce routeur et pas à Treg ([comment faire](docs/own-key.md)).

Tout le reste demeure sur votre machine. La liste complète est dans [SECURITY.md](SECURITY.md), et [PRIVACY.md](PRIVACY.md) est la déclaration de confidentialité : ce qui quitte votre machine, ce qui est stocké et où.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="Vos questions sont posées de l'une de trois façons : par votre agent de code à son éditeur, sur votre compte ; par Treg aux applications qu'utilisent les acheteurs ; ou par votre propre routeur. Les réponses reviennent dans une base de données locale. L'évaluation, le volume et init --site envoient un peu plus, Slack, les pages web publiques et les journaux serveur sont facultatifs, et il n'y a ni serveur Marmalade, ni compte, ni télémétrie.">
  </picture>
</p>

Plus d'informations sur Treg, pour les réponses des applications elles-mêmes :

- [treg.to/pricing](https://treg.to/pricing) - ce que coûte chaque appel
- [treg.to/docs](https://treg.to/docs) - comment fonctionnent les clés et les appels
- [treg.to/mcp/](https://treg.to/mcp/) - tous les outils Treg dans votre agent, pas seulement ces neuf
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - le guide de Treg pour le travail go-to-market avec ces outils

## FAQ

**Existe-t-il une alternative gratuite et open source aux outils payants de suivi de la visibilité dans l'IA ?** Oui. Marmalade est sous
licence MIT et tourne sur votre machine sans abonnement. Vous ne payez que les appels d'API. D'autres outils open source
sont dans [docs/alternatives.md](docs/alternatives.md).

**Combien coûte le suivi de la visibilité d'une marque dans la recherche IA ?** Avec Marmalade, rien de plus que votre
forfait en passant par un agent de code que vous avez déjà. Pour les applications qu'utilisent les acheteurs, environ
$1.12 par scan pour 50 questions sur six moteurs : environ $4.80 par mois à raison d'un scan par semaine, environ $34 avec un scan par jour. Il
n'y a pas d'abonnement ; le coût, ce sont les appels d'API, et le prix de chaque scan s'affiche avant son lancement.

**Quels concurrents ChatGPT recommande-t-il à notre place ?** Le rapport de Marmalade montre, pour chaque question,
quelles marques chaque moteur a nommées. `marmalade discover` liste les noms que les moteurs citent régulièrement et que
vous ne suivez pas encore, et `marmalade why ID` montre ce que les pages citées par les moteurs ont et que la vôtre n'a pas.

**Comment le coût se compare-t-il à plus grande échelle ?** L'écart se réduit quand le volume grandit. À 1 000 questions par jour,
la facture d'API devient une vraie dépense. Tous les forfaits, la méthode, et ce que le prix des outils payants vous apporte
et que Marmalade ne fait pas sont dans [docs/compare.md](docs/compare.md).

**Peut-on se fier aux chiffres quand les réponses de l'IA changent à chaque fois ?** Lisez-les avec leur marge de bruit. Chaque
chiffre de visibilité en a une, et un écart à l'intérieur de cette marge relève du hasard.

Plus de questions, y compris sur Windows : [docs/faq.md](docs/faq.md). Quand quelque chose ne va pas :
[docs/troubleshooting.md](docs/troubleshooting.md).

## Documentation

| Pour commencer | En conditions réelles | Référence |
| - | - | - |
| [Vos dix premières minutes](docs/quickstart.md) | [Un rapport dans Slack, Discord ou Teams chaque jour](docs/slack.md), [Agency Mode](docs/agencies.md) | [Toutes les commandes](docs/commands.md), [complétion par tabulation](docs/completion.md), [les guides de votre version](docs/docs-command.md) |
| [D'une réponse à une page](docs/next-steps.md) | [Le programmer](docs/schedule.md), [un contrôle sur chaque pull request](docs/gate.md), [une veille quotidienne](docs/watch.md) | [Toutes les clés de configuration](docs/configuration.md) |
| [FAQ](docs/faq.md) et le [glossaire](docs/glossary.md) | [L'utiliser depuis votre agent](docs/agent.md), [l'ajouter à votre agent](docs/install.md), [depuis Muse](docs/muse.md) | [Comment les chiffres sont calculés](docs/scoring.md), [le benchmark](docs/benchmark.md) |
| [Dépannage](docs/troubleshooting.md) | [Ce que coûtent les outils payants](docs/compare.md), [autres outils open source](docs/alternatives.md) | [Moteurs et coûts](docs/engines.md), [comment il est construit](docs/architecture.md), [quels paquets l'IA choisit](docs/picks.md) |
| [Un vrai exemple de rapport](examples/live-report/), [qui l'IA nomme](examples/who-gets-named/) | [L'IA sur votre site](docs/traffic.md), [est-ce que ça a marché ?](docs/impact.md), [un rapport cliquable](docs/ui.md), [les correctifs dans votre code](docs/fix.md) | [La marche à suivre pour les agents d'IA](AGENTS.md) |
| [Ajouter un pack de questions, ou une autre extension](CONTRIBUTING.md) | [L'audit du site et le score de préparation à l'IA](docs/audit.md), [qui vous êtes, pour un moteur](docs/identity.md), [copies Markdown](docs/twins.md) | [Les chiffres IA de Bing et de Google](docs/webmaster.md) |

## Là où Marmalade s'arrête

Marmalade vous donne le plan, le brief, les instructions pour votre agent, un premier brouillon quand vous le
demandez, et la vérification du brouillon. Vous, une personne ou votre agent terminez la page, et votre agent
n'ouvre une pull request que lorsque vous le dites. Le rapport est un fichier que vous ouvrez, et la planification
passe par cron, launchd, le Planificateur de tâches Windows ou une GitHub Action. `marmalade fix` écrit des fichiers
dans le dépôt de votre site et s'arrête là : il ne fait ni commit, ni push, ni déploiement.

## Les fichiers d'un projet

`marmalade.toml` liste votre marque, vos concurrents, vos moteurs et vos questions ; chaque question est une entrée
`[[prompt]]`. `facts.md` contient ce qui est vrai sur votre produit, pour qu'une réponse erronée puisse être repérée. `marmalade.db`
garde tout ce qui a été demandé et répondu, et `marmalade export` l'écrit en CSV. Toute clé que vous ajoutez, celle de Treg ou celle de votre routeur, se trouve dans
`.env`.

[Démarrage rapide](docs/quickstart.md) - [Dépannage](docs/troubleshooting.md) - [Journal des modifications](CHANGELOG.md) - [Contribuer](CONTRIBUTING.md) - [Sécurité](SECURITY.md) - [Confidentialité](PRIVACY.md) - Licence MIT.
