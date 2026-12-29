<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade: descubre qué marcas recomienda la IA a tus compradores.">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;Español&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center"><sub>Esta es una traducción. La versión actual es el <a href="README.md">README en inglés</a>.</sub></p>

<p align="center">Creado por <a href="https://github.com/AlexjComeau">Alex Comeau</a></p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="Pruebas"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="Licencia MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 o superior">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="Sin dependencias">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="Respuestas calificadas por Jev 1.14"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Marmalade en Glama"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/demo/">Informe de demostración</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://alexjcomeau.github.io/marmalade/guides/">Guías</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">Documentación</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">Comparativa</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">Registro de cambios</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">Discusiones</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## Deja de pagar cientos de dólares por AEO / GEO.

**Marmalade es un rastreador de visibilidad en IA, gratuito y de código abierto: les hace a ChatGPT, Gemini,
Perplexity y otros cuatro motores de IA las preguntas que hacen tus compradores, te muestra qué marcas
recomiendan y ordena por prioridad qué escribir o corregir para que te nombren a ti también.**

**Pásaselo a tu agente.** Pega una línea en Claude Code, Codex, Cursor o cualquier agente de código:

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

Unos 15 minutos después, por $0, tu agente vuelve con esto:

| | |
| - | - |
| **Una puntuación de preparación para la IA, con sus arreglos** | Hasta 19 comprobaciones de si los bots de IA pueden llegar a tu sitio y leerlo, una puntuación sobre 100 con su posición entre sitios de startups, y un borrador de cada arreglo que puede escribir, con una lista de tareas que termina en una sola pull request |
| **Una comprobación de identidad** | Si tu página de inicio le dice a un motor qué empresa eres, los sitios que comparten tu nombre y el JSON-LD para pegar |
| **Un borrador de llms.txt** | El índice sencillo de tus páginas clave que los agentes leen primero, redactado a partir de tu sitemap |
| **Gemelos en Markdown** | Una copia en Markdown de cada página, el texto que los bots de IA leen con más facilidad |
| **Un primer vistazo** | Diez preguntas de tus compradores, hechas con el agente de código que ya tienes, y un informe de a quién nombran |
| **El plan** | Qué escribir o corregir primero, ordenado según a cuántas respuestas afecta cada acción |

Sin cuenta, sin tarjeta y sin clave. El primer vistazo necesita Claude Code, Codex o Gemini CLI con la sesión
iniciada en tu máquina. Se ejecuta con el plan que tienes con él, así que tu agente pregunta antes de empezar. Las
respuestas vienen del modelo del propio agente, que puede diferir de lo que muestra la app de ChatGPT, y el informe
las etiqueta así. Un sitio que no muestra texto antes de que se ejecute JavaScript recibe primero ese arreglo, y
sus gemelos en Markdown después. Añade una clave cuando quieras las respuestas de las propias apps.
[AGENTS.md](AGENTS.md) es el manual que tu agente sigue, paso a paso.

¿Tienes una agencia que vende servicios de búsqueda con IA? Pega esto en su lugar, y tu agente configura
[Agency Mode](#agency-mode) con tus primeros clientes:

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

Cómo configurarlo en Claude Code, de principio a fin (1:37):

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

En AEO (optimización para motores de respuesta), Marmalade es una alternativa de código abierto a Profound,
Peec AI y Jam. Funciona en tu máquina y guarda cada respuesta. Para seguir las apps que usan los compradores, solo pagas las
llamadas a la API: unos **$4.80 al mes** por 50 preguntas en seis motores cada semana. El plan de entrada de Jam
ofrece el mismo seguimiento por $144 al mes ([todos los planes comparados](docs/compare.md)).

<p align="center">
  <img src="docs/demo.gif" width="800" alt="Un comando crea un proyecto de ejemplo y luego se abre el informe: puntuaciones, una línea de tendencia y una clasificación">
</p>

Míralo antes de instalarlo: [el informe de demostración](https://alexjcomeau.github.io/marmalade/demo/), o
[un informe real sobre PostHog](https://alexjcomeau.github.io/marmalade/posthog/) ([sus archivos](examples/live-report/)),
que reunió 118 respuestas de cinco motores y costó 20 céntimos. También hay tarjetas que muestran
[a quién nombra la IA](examples/who-gets-named/) en analítica de producto, CRM y email marketing.

## Empieza

Para ejecutarlo tú, instálalo desde una terminal:

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

¿Es tu primera vez con pipx? [Instálalo primero](https://pipx.pypa.io). Si prefieres uv: `uv tool install marmalade-ai`. Para actualizarlo más adelante, usa
`pipx upgrade marmalade-ai`, y para desinstalarlo, `pipx uninstall marmalade-ai`. Las notas para Windows están en
las [FAQ](docs/faq.md). ¿Sin terminal?
[La plantilla](https://github.com/AlexjComeau/marmalade-template) ejecuta Marmalade cada semana en las máquinas de GitHub y se configura
desde el navegador; [la plantilla para agencias](https://github.com/AlexjComeau/marmalade-agency-template) hace lo mismo con cada cliente.

Autocompletado con el tabulador para bash, zsh y fish: [docs/completion.md](docs/completion.md). `marmalade docs`
imprime las guías que venían con la versión que tienes instalada, para ti o para tu agente:
[docs/docs-command.md](docs/docs-command.md).

1. **Puntúa tu sitio gratis.** `marmalade audit yoursite.com` hace hasta 19 comprobaciones de si los bots de IA
   pueden leer tu sitio, da una puntuación sobre 100 y dice qué porcentaje de un conjunto de sitios de startups
   sacó una más baja ([qué sitios](docs/benchmark.md)). Añade `--kit fixes` y escribe en una carpeta un borrador
   de cada arreglo que puede hacer, con una lista de tareas que termina en una sola pull request. Añade `--all`
   para leer hasta 500 páginas de tu sitemap (`--pages` sube ese límite hasta 5,000) y nombrar las que los bots
   de IA no pueden leer o usar, `--vs rival.com` para poner tu sitio junto a otros cuatro como máximo,
   comprobación por comprobación, o `--html` para escribir la auditoría como una sola página que puedes entregar
   a otra persona ([la auditoría](docs/audit.md)). No necesita clave ni proyecto. `marmalade gate` ejecuta la
   misma comprobación en cada pull request y hace fallar los que empeoran el resultado ([el control en pull
   requests](docs/gate.md)).
2. **Elige cómo pregunta Marmalade.** No hay cuenta de Marmalade, y puedes combinar las tres formas en un mismo proyecto.

   | | Qué responde | Qué cuesta |
   | - | - | - |
   | **Tu agente de código**: Claude Code, Codex o Gemini CLI | el modelo del propio agente, con lo que sabe | nada más allá de tu plan, sin clave |
   | **Tu clave de router**: OpenRouter o uno propio | cualquier modelo por API | los precios de tu router |
   | **Una clave de [Treg](https://treg.to)** | las apps que usan los compradores: ChatGPT, Gemini, Perplexity, Google AI Mode y AI Overviews, Copilot, Claude | por respuesta, la mayoría por menos de un céntimo |

   Las respuestas de un agente de código no son las de la app de ChatGPT, así que el informe las mantiene aparte.
   Solo una clave de Treg llega a las propias apps ([qué mide cada forma](docs/own-key.md)). O hazlas a mano, gratis: `marmalade paste`
   escribe en un archivo las preguntas de esta semana, tú haces cada una en ChatGPT, Gemini o Google, pegas las
   respuestas en el archivo y `marmalade paste --import FILE` las guarda como las de un escaneo.
3. **Configura y echa un primer vistazo.** `marmalade start yoursite.com` detecta lo que tienes. Si Claude Code,
   Codex o Gemini CLI tiene la sesión iniciada y no hay clave, te ofrece usar el agente (`--engine claude_code`, `codex` o
   `gemini_cli` lo elige sin preguntar); si usas una clave de Treg, te la
   pide sin mostrar lo que escribes y la guarda en el archivo `.env` del proyecto. Cuando dices que sí, redacta
   tus competidores y unas 25 preguntas a partir de tu página de inicio. Luego ofrece un primer vistazo: 10
   preguntas en tu agente, o en ChatGPT, Google AI Overviews y Perplexity por unos 5 céntimos con una clave.
   Pregunta antes de cada paso que gasta y abre tu informe al final.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="marmalade start sin clave de Treg y con Claude Code en la máquina: ofrece Claude Code, redacta con él 5 competidores y 25 preguntas, hace 10 preguntas con tu propio plan sin costo de Treg y escribe tu informe. Codex y Gemini CLI funcionan igual.">
  </picture>
</p>

4. **Revisa el borrador y luego escanea todo.** `start` crea una carpeta de proyecto, `marmalade-yoursite-com`.
   Lee su `marmalade.toml`, el archivo que lista tu marca, tus competidores y tus preguntas. Corrige cualquier
   competidor en el que se haya equivocado y quita las preguntas que ningún comprador haría. Después:

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` muestra su precio primero y se detiene en `max_cost` de marmalade.toml. `marmalade schedule` lo programa
   con una línea de cron, una tarea de launchd en macOS, una tarea programada de Windows o un [flujo de trabajo de GitHub Actions](examples/scheduled-scan/marmalade.yml)
   que se ejecuta aunque tu computadora esté apagada. Añade un webhook de Slack, Discord o Teams a `.env` y cada
   ejecución publica allí las cifras principales ([dos minutos de configuración](docs/slack.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="Los cinco pasos y sus comandos: configurar (init, doctor), escanear (scan), leer (report, changes), corregir (plan, why, verify), repetir (run, schedule, slack).">
  </picture>
</p>

¿Aún no tienes clave? `marmalade demo --open` crea un proyecto inventado y abre su informe. Dentro de un
proyecto, basta con ejecutar `marmalade` para saber cómo van las cosas y qué toca hacer. [Tus primeros diez minutos](docs/quickstart.md)
ofrece un recorrido corto para una empresa de software, un negocio local, una agencia y un proyecto de código abierto.
Las palabras propias del producto, como primer vistazo, el plan y el brief, se definen en el [glosario](docs/glossary.md).

## Cómo funciona

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="Tus preguntas se hacen de una de tres formas: con un agente de código que ya tienes, sin clave; con una clave de Treg, para las apps que usan los compradores, como ChatGPT, Gemini y Google; o con una clave de router propia, para cualquier modelo por API. Cada respuesta se guarda en tu máquina. Con las respuestas obtienes el informe, el plan y un servidor MCP para tu agente.">
  </picture>
</p>

Marmalade hace cada pregunta de la forma que elegiste y guarda la respuesta completa en tu máquina. Todo lo demás,
desde las puntuaciones hasta el plan, se calcula a partir de esas respuestas guardadas, y el informe dice de qué
forma se obtuvo cada una: App, API o Agente de código.

Con una clave de Treg o de OpenRouter, [Jev](docs/judging.md), un modelo de decisión de TypeSafe, califica cada
respuesta una sola vez, por unos $0.0001 cada una. Jev decide a qué marcas se refiere de verdad una
respuesta, para que una palabra común, u otra empresa con tu nombre, no cuente como tuya. También califica cómo
describe la respuesta a cada marca, cuál recomienda y si acierta con tus datos. Devuelve etiquetas y
probabilidades, nunca texto propio, y la versión del modelo se guarda junto con la calificación
([qué se le pregunta a Jev, palabra por palabra](docs/judging.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start lee tu sitio en una sola llamada, por menos de un céntimo, y redacta 5 temas con 5 formulaciones cada uno. Un tema, agency crm, abierto: una formulación que nombra tu nicho, un caso concreto, una formulación «best», una en tono de chat y otra sobre cómo hacer algo. Ninguna pregunta te nombra a ti ni a un competidor.">
  </picture>
</p>

## Qué obtienes

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="El informe de marmalade con datos de demostración: un resumen de una frase, las tres primeras acciones, visibilidad, cuota de citas, posición media, una línea de tendencia y una clasificación">
  </picture>
</p>

### Tres cifras

| Cifra | Significado |
| - | - |
| Visibilidad | El porcentaje de respuestas que te nombran |
| Cuota de citas | El porcentaje de respuestas que enlazan a tu sitio |
| Posición media | Dónde quedas entre las marcas que sigues, cuando se te nombra |

Una visibilidad del 40% significa que 40 de cada 100 respuestas contadas te nombraron. Las respuestas varían de
un escaneo al siguiente, así que cada cifra lleva un margen de ruido, y un cambio menor que ese margen se
marca como "dentro del ruido". Las preguntas que ya nombran a tu marca o a un competidor se hacen, pero se
dejan fuera de las puntuaciones, así que las cifras salen de preguntas en las que cualquier marca podría ganar.
Cada cifra se calcula a partir de respuestas como esta ([cómo, en detalle](docs/scoring.md)):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="Una respuesta de IA inventada a 'best crm for a small agency' que nombra tres marcas con Lumen en segundo lugar, cita un enlace del propio sitio de Lumen y se califica por tono, y cómo contribuye a Visibilidad, Cuota de citas y Posición media.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="Una visibilidad del 43% sobre 118 respuestas tiene un margen de más o menos 9 puntos, del 34% al 52%. Frente al siguiente escaneo, un 47% queda dentro del ruido y un 58% es un cambio real. Con más respuestas el margen se estrecha: más o menos 19 con 25, 9 con 118 y 6 con 300.">
  </picture>
</p>

### A quién nombran y cómo

- **Una clasificación** frente a los competidores que elijas, con la cuota de voz de cada marca, una línea de
  tendencia y desgloses por motor, tema, pregunta, etapa del comprador, quién pregunta y audiencia.
- **Un mapa de competidores desde el primer informe.** Muestra a quién nombran las respuestas en cada tema, incluidos
  los nombres que aún no sigues. `marmalade discover` lista esos nombres, y `marmalade add-competitor` empieza
  a seguir uno volviendo a leer las respuestas que ya tienes, así que no se vuelve a preguntar nada.
- **Cómo te describe la IA.** La frase más reciente que cada motor escribió sobre ti, lado a lado, con el tono
  de cada mención. Las respuestas que te nombran se contrastan con tu `facts.md`, y se marca un precio erróneo,
  un plan erróneo o la descripción de un producto distinto.
- **Tu nicho y el resto.** Define `niche`, o deja que Marmalade lo detecte en tus preguntas, y el informe divide
  tus cifras entre las preguntas que lo nombran y el resto.
- **Qué instalan las respuestas de la IA.** Si publicas un paquete, `marmalade picks` lista los paquetes que
  instalan o importan tus respuestas guardadas, con los agentes de código primero. Indica los tuyos en
  `packages` dentro de marmalade.toml y muestra además qué se eligió cuando no fue el tuyo
  ([cómo](docs/picks.md)). Gratis.
- **Las propias respuestas.** Abre cualquier pregunta del informe para leer lo que dijo cada motor, con todas las
  marcas seguidas resaltadas, y las páginas que citó, agrupadas por tipo: tu sitio, sitios de competidores,
  sitios de reseñas, comunidad y documentación.

### Qué corregir

`marmalade analyse` convierte las respuestas en el plan: acciones de cinco tipos, ordenadas por prioridad.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="Cinco cosas que pueden mostrar las respuestas llevan cada una a un tipo de acción (Escribir una página, Corregir una página, Configuración del sitio, Aparecer en una lista, Participar en un hilo). El plan las ordena por la parte de las respuestas que tocan, con los bots de IA bloqueados en primer lugar.">
  </picture>
</p>

Cada acción indica cuántas respuestas la respaldan y viene con instrucciones que puedes dar a tu propio agente de
IA. `marmalade next` dice qué conviene hacer ahora. `marmalade brief ID` escribe un brief de página a partir de las
respuestas y de las páginas que citan los motores: quién se nombra en tu lugar, qué tienen esas páginas que la tuya
no, un esquema y los datos que puedes usar. Tu agente o un redactor escribe el borrador de la página, o
`marmalade draft ID` escribe un primer borrador a partir del brief y tus datos, a través de Treg o de un agente de
código en tu máquina. Para una acción que pide a un sitio que te incluya, o que corrija lo que dice de ti,
`marmalade draft ID` escribe en su lugar el correo que hay que enviar: es gratis, y no se envía nada. La revisión
del borrador, `marmalade check draft.md --for ID`, contrasta cualquier borrador con el brief y señala todas las
cifras que no estén en tu archivo de datos.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="El ciclo: escanear, decidir con marmalade next, obtener un brief, tu agente escribe la página, revisar el borrador, verificar en el siguiente escaneo.">
  </picture>
</p>

`marmalade why ID` lee las páginas que citan los motores para una pregunta y lista en qué se diferencian de la
tuya, por ejemplo una tabla comparativa, unas preguntas frecuentes, precios, una fecha o datos estructurados.
Muestra lo que tienen esas páginas; no puede decir por qué un motor las eligió. Cuando la página esté publicada,
márcala con `marmalade action ID --status shipped --url https://...`, sigue escaneando, y `marmalade verify` te
dice si las respuestas cambiaron o si la página nueva fue citada. El ciclo completo, paso a paso:
[docs/next-steps.md](docs/next-steps.md).

### Alertas, datos y extras

- **Alertas.** Una pregunta perdida en tres motores, un dato erróneo o un motor caído encabezan el informe, el
  resumen y el mensaje de Slack, Discord o Teams. `marmalade changes` imprime lo que cambió desde el último escaneo.
- **Lo que las respuestas guardadas ya te dicen.** El informe también muestra hasta qué punto son favorables las menciones de
  cada marca a lo largo del tiempo, las preguntas que casi tienes (tu sitio citado pero sin nombrarte, o un competidor
  nombrado solo un poco más a menudo que tú), de dónde saca cada motor sus respuestas por tipo de sitio, las páginas de
  terceros en que se apoyan los motores y qué marcas se nombran junto a ellas, y, desde el último escaneo, tus páginas citadas
  por menos respuestas y las páginas de competidores citadas por primera vez. Todo a partir de las respuestas que ya
  tienes, sin preguntar nada de nuevo.
- **Un borrador de llms.txt.** `marmalade llms-txt yoursite.com` escribe el índice sencillo de tus páginas clave que
  los agentes de IA leen primero, a partir de tu sitemap y del título y la descripción de cada página. Es gratis, no
  necesita proyecto. Es un borrador: léelo antes de publicarlo.
- **Quién eres para un motor.** `marmalade identity yoursite.com` comprueba que tu página de inicio diga qué
  empresa eres: datos estructurados, enlaces a tus otros perfiles, un mismo nombre en todas partes. Lista los sitios
  que comparten tu nombre, con los que un motor puede confundirte, y redacta el JSON-LD para pegar. Gratis y sin
  necesidad de proyecto ([detalles](docs/identity.md)).
- **Gemelos en Markdown.** `marmalade twins --from dist` escribe junto a cada página una copia en Markdown sencillo
  (`/pricing.md` para `/pricing`), el texto que los bots y agentes de IA leen con más facilidad. También funciona con
  un sitio ya publicado, muestra la configuración para Netlify, Cloudflare, Vercel, Next.js, nginx o GitHub
  Pages y comprueba que GPTBot las reciba ([detalles](docs/twins.md)).
- **Un robots.txt que deja entrar a los bots de respuesta.** `marmalade robots yoursite.com` redacta tu robots.txt
  con el cambio más pequeño que permite leer el sitio a los bots que responden preguntas. Todas las reglas que
  escribiste para otros rastreadores se mantienen, y bloquear los bots que solo recogen datos de entrenamiento es
  decisión tuya. Gratis y sin necesidad de proyecto.
- **Los arreglos, en el código de tu sitio.** `marmalade fix yoursite.com --dry-run` muestra lo que escribiría
  en el repositorio de tu sitio: robots.txt, llms.txt, llms-full.txt, la clave de IndexNow, el JSON-LD de
  identidad y la comprobación para pull requests, cada cosa solo cuando está claro dónde va. Sin `--dry-run` los
  escribe en una rama nueva de git. Nunca hace commit ni push, y `marmalade fix --undo` deshace la última
  ejecución ([cómo](docs/fix.md)). Gratis.
- **Una vigilancia de tu sitio.** `marmalade watch yoursite.com` ejecuta la auditoría gratuita y dice qué cambió
  desde la ejecución anterior: una comprobación que ahora falla o ha empeorado, o una que vuelve a pasar.
  `--cron`, `--launchd`, `--windows` o `--github` muestran o escriben una programación diaria, y las alertas
  llegan al webhook de Slack, Discord o Teams que configures ([cómo](docs/watch.md)).
- **Muchos sitios a la vez.** `marmalade audit --batch sites.txt --csv scores.csv` puntúa cada sitio de un archivo y
  escribe una fila por cada uno. `marmalade indexnow` avisa a Bing, y a los motores que leen IndexNow, de que una
  página es nueva o ha cambiado ([ambos en la guía de la auditoría](docs/audit.md)).
- **Lo que informan Bing y Google.** `marmalade webmaster` lee las exportaciones que descargas del informe AI
  Performance de Bing Webmaster Tools y del informe de IA generativa de Search Console: citas, las búsquedas que hizo
  la IA e impresiones en IA. Cada página aparece junto a tus respuestas seguidas, y las búsquedas de Bing que no
  sigues vienen con el comando para añadirlas ([cómo](docs/webmaster.md)).
- **Demanda.** `marmalade volume` estima con qué frecuencia la gente pregunta a las herramientas de IA por cada
  tema y cada marca que sigues, por alrededor de un céntimo. Los temas más consultados hacen subir sus acciones en el plan.
- **Bots de IA en tu sitio.** `marmalade traffic access.log` lee los registros de tu propio servidor: qué bots de
  IA leen qué páginas, dónde encuentran errores y cuántas personas llegaron desde respuestas de IA. Si no tienes
  registros a mano, dale el CSV de fuentes o de referentes de Google Analytics 4, Plausible, Fathom, Matomo o
  Simple Analytics. Es gratis, y nada de tus registros se envía a ninguna parte ([cómo obtener los registros](docs/traffic.md)).
- **La prueba de que el trabajo funcionó.** `marmalade proof` lista cada página que publicaste con la visibilidad en
  sus preguntas antes y después de publicarla, y una cita de las respuestas de entonces y de ahora. El informe lo muestra
  cerca del principio, y muestra dónde te nombra la IA, por pregunta y motor, en un mapa de calor.
- **Los rivales y los sitios con los que ganan.** `marmalade rivals` muestra las preguntas que domina cada competidor
  y las páginas que las ganan. `marmalade outreach` lista los sitios de terceros que citan las respuestas, con qué
  frecuencia te nombran y qué hacer con cada uno.
- **Tarjetas para compartir.** `marmalade card` dibuja con tus respuestas una imagen de "a quién nombra la IA", con
  tu marca en naranja. `--wins` crea una por cada pregunta en la que un motor te nombró en el último escaneo y no en
  el anterior, y `--animate` un gráfico de cómo se mueve tu parte escaneo a escaneo (MP4 y GIF con Chrome y ffmpeg).
  Gratis.
- **Una insignia para tu README.** `marmalade badge` escribe una insignia que dice en cuántas respuestas de la IA
  apareces, y el escaneo programado la mantiene al día. `marmalade audit yoursite.com --badge` imprime una con tu
  puntuación de preparación para la IA. Ambas son gratis.
- **Agentes de código y modelos de tu router como motores.** Añade `claude_code`, `codex` o `gemini_cli` a `engines`
  y las mismas preguntas van a ese agente en tu máquina, para que puedas ver si los agentes de código recomiendan
  una herramienta para desarrolladores. Añade `api:` y el nombre de un modelo y van a ese modelo con tu propia clave de router. El
  informe muestra ambos separados de las respuestas de las apps ([cómo](docs/own-key.md)).
- **Un informe en el que puedes hacer clic.** `marmalade ui` abre el informe como una página en tu propio ordenador: cambia
  el estado de una acción, añade una pregunta o un competidor, actualiza el plan y lanza la revisión del sitio, todo gratis.
  Los escaneos y los borradores se quedan en la terminal con su precio ([cómo](docs/ui.md)).
- **Tus datos como archivos.** `marmalade export` escribe las cifras, el plan y cada respuesta guardada como CSV, y
  `marmalade report --md` escribe una versión corta en Markdown para un pull request o una wiki.
- **Varios clientes.** [Agency Mode](#agency-mode) lleva toda una cartera de clientes desde una carpeta. Sin él,
  `marmalade overview` lee la carpeta de proyecto de cada cliente y escribe una sola página con todos.
- **Un informe que puedes acotar.** La tabla de preguntas se puede filtrar por tema, por quién pregunta y por motor, y un cuadro de
  búsqueda encuentra una palabra en las preguntas y en las respuestas que hay debajo.
- **El informe en tu idioma.** Sus etiquetas y frases están también en español, francés, alemán, portugués,
  japonés y chino, según `language` en marmalade.toml o `[report] language`.
- **Varios países en un proyecto.** Da a una pregunta su propio `country` (y `language`) y se hace como la haría un
  comprador de allí; el informe separa las cifras por país y la tabla de preguntas filtra por él. Las mismas palabras en dos
  países son dos preguntas.
- **Tus preguntas actuales.** `marmalade add-prompt --from export.csv` importa una lista de otro rastreador o de
  una hoja de cálculo. `marmalade suggest --from calls.txt` le pasa a tu agente las notas de llamadas de venta o
  los tickets de soporte, y él saca las preguntas que hacen tus compradores con sus propias palabras.

## Agency Mode

Lleva un servicio de búsqueda con IA para tus clientes desde una sola carpeta. Pega en tu agente de código la línea
para agencias del principio de esta página, o ejecuta tú `marmalade agency setup`: te pide el nombre, el contacto,
el color y el logo de tu agencia y tus primeros clientes, prepara sus borradores, ofrece un primer escaneo y abre
HQ. `marmalade agency init` configura solo el espacio de trabajo; `agency add` da de alta cada cliente a partir de
su página de inicio (un sitio, o un CSV de tu cartera); `agency pitch prospect.com` prepara un resumen de una página
para una llamada de ventas: con qué frecuencia lo nombra la IA, a quién nombra en su lugar y los tres trabajos que lo
cambiarían. `agency run` escanea todos los clientes activos dentro de los topes de gasto mensuales y por cliente que
fijes, y pregunta antes de gastar. Los informes para clientes llevan tu logo, tu color y tu contacto, y se pueden imprimir
en PDF; pon `whitelabel = true` y desaparece también la línea "Made with Marmalade". `agency schedule` ejecuta todos
los clientes cada lunes dentro de tus topes y publica el resumen de HQ en tu Slack, Discord o Teams.
`agency monthly` escribe el informe mensual de dos páginas de cada cliente, `agency portal` una página por cliente en
un enlace no listado, `agency deck` convierte un pitch en seis diapositivas y `agency prospects "dentist" --city Austin`
lista los negocios que la IA deja fuera en una categoría: tus clientes potenciales. ¿Sin terminal?
[La plantilla para agencias](https://github.com/AlexjComeau/marmalade-agency-template) lo ejecuta todo en las
máquinas de GitHub, y se configura desde el navegador.

`agency hq` escribe HQ, el panel de la agencia para el lunes por la mañana: la visibilidad de todos los clientes a lo
largo del tiempo, cada cliente frente a su principal rival, qué clientes te necesitan, los urgentes primero, y la
regla que puso ahí a cada uno (una caída real, un dato erróneo, un escaneo antiguo, nada publicado, una renovación
que se acerca sin que haya subido la visibilidad), la cobertura en cada motor, las renovaciones, el presupuesto y la cartera con sus
tendencias, y el tablero de trabajo: el de todos los clientes, por fase, con la carga de cada responsable.
`marmalade agency demo --open` crea una agencia inventada con 8 clientes, gratis.
[La guía](docs/agencies.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/agency-hq-dark.png">
    <img src="docs/agency-hq-light.png" width="900" alt="HQ de una agencia de demostración: cifras clave, visibilidad de cada cliente a lo largo del tiempo, cada cliente frente a su principal rival y los clientes que requieren atención">
  </picture>
</p>

## Úsalo desde tu agente

`marmalade init` conecta tus agentes de IA al configurar un proyecto. Escribe la configuración de MCP que Claude
Code, Cursor y VS Code leen al abrir la carpeta (MCP es la forma estándar en que un agente llama a una herramienta),
y un `AGENTS.md` que le dice a cualquier agente qué comandos cuestan dinero. `marmalade connect` hace lo mismo con
un proyecto existente, y `marmalade connect --client NAME` escribe la configuración para Codex, Gemini CLI, Zed y
otros agentes ([docs/install.md](docs/install.md)). Todo comando que un agente necesita imprime JSON con `--json`.
El servidor también ofrece las rutinas del plugin como prompts de MCP y el informe, el plan y los datos como
recursos, y `marmalade schema` describe cada comando para un agente en un solo documento JSON. Para otro cliente
MCP, añade el servidor tú mismo:

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

El servidor figura en el [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) oficial como `io.github.AlexjComeau/marmalade`, y en [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade).

El plugin añade las mismas herramientas más siete comandos: `/marmalade:setup`, `/marmalade:site-check` (las
comprobaciones gratuitas de tu sitio), `/marmalade:report`, `/marmalade:next-action`, `/marmalade:build-page` y,
para agencias, `/marmalade:monday` y `/marmalade:pitch`. Cada uno necesita que Marmalade esté instalado antes.

| Agente | Instalación |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`, y luego `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`, y luego instala Marmalade desde `/plugins` |
| Cursor | Copia la carpeta del [plugin](plugin/) en `~/.cursor/plugins/local/marmalade` y ejecuta Developer: Reload Window. El botón de abajo añade únicamente el servidor MCP. |
| Otros agentes | `npx skills add AlexjComeau/marmalade` instala las siete skills de abajo (requiere Node.js 22.20 o superior) |
| Cualquier otro agente, solo el servidor MCP | `marmalade connect --list`, y luego `marmalade connect --client NAME` en tu proyecto |
| Enlaces de instalación | [VS Code, Kiro, Cursor, LM Studio y Goose](docs/install.md#install-links): un enlace añade el servidor MCP, y después indicas la carpeta de tu proyecto |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="Añadir el servidor MCP de Marmalade a Cursor" height="32"></a>

### Skills para tu agente

| Skill | Qué puede hacer tu agente con ella |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | Configurar el seguimiento, calcular el precio de un primer escaneo, ejecutarlo cuando des el visto bueno y leer el informe |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | Comprobar si los bots de IA pueden leer tu sitio y corregir lo que los bloquea. Gratis |
| [ai-identity-check](plugin/skills/ai-identity-check/SKILL.md) | Comprobar que tu página de inicio diga qué empresa eres y redactar el JSON-LD. Gratis |
| [ai-markdown-twins](plugin/skills/ai-markdown-twins/SKILL.md) | Comprobar o escribir una copia en Markdown de cada página para los bots de IA. Gratis |
| [ai-webmaster-reports](plugin/skills/ai-webmaster-reports/SKILL.md) | Leer las cifras de IA de Bing y de Google en las exportaciones que descargas. Gratis |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | Leer, desde tus registros, qué bots de IA te visitan y quién llega desde respuestas de IA. Gratis |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | Convertir una pregunta que pierdes en un brief, una página y un borrador revisado |

¿No tienes Node.js 22? Copia las carpetas de [plugin/skills](plugin/skills/) en la carpeta de skills de tu agente,
por ejemplo `.claude/skills/` en tu proyecto para Claude Code.

Las herramientas configuran un proyecto, leen las respuestas guardadas, trabajan el plan, escriben briefs y
revisan borradores. También pueden ejecutar la auditoría del sitio, comparar tu sitio con los de tus
competidores, decir qué cambió desde el último `marmalade watch` y mostrar lo que escribiría `marmalade fix`,
sin escribirlo. Las comprobaciones del sitio funcionan en cualquier carpeta, sin proyecto, y `start_project` crea
un proyecto para un agente que no tiene terminal. `/marmalade:build-page` escribe la página y la publica como
pull request solo cuando tú lo indicas. Las respuestas tienen un tamaño pensado para un modelo, con las listas
largas página a página, y ninguna herramienta MCP gasta dinero. Un comando de pago llega a tu agente marcado
como de pago, y el agente lo ejecuta solo después de decirte el precio y de que tú digas que sí. `get_report` da
a tu agente las cifras del informe y la ruta de la página que ha escrito, así que el agente puede decirte dónde
está el informe o abrírtelo. Configuración para otros clientes y lista completa de herramientas:
[docs/agent.md](docs/agent.md).

## Cuánto cuesta

Un agente de código no cuesta nada más allá del plan que tienes con él. Para las apps que usan los compradores, le
pagas a Treg por las llamadas y nada más. Estas son las estimaciones por respuesta que usan la revisión de
configuración (`marmalade doctor`) y `--dry-run`:

| Motor | Por respuesta |
| - | - |
| Google AI Mode, Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

50 preguntas en los primeros seis motores son 300 respuestas, unos $1.12 por escaneo. Si es semanal, son unos $4.80
al mes; si es diario, unos $34. Claude viene desactivado por defecto, porque una respuesta de Claude cuesta más que los
otros seis motores juntos. Treg informa el costo real de cada llamada y Marmalade lo guarda con cada respuesta.
`max_cost` en `marmalade.toml` limita un escaneo: una llamada solo empieza si su estimación aún cabe dentro del límite.
Los precios medidos, con llamadas reales del 26 de noviembre de 2026, y la herramienta de Treg de cada motor están en
[docs/engines.md](docs/engines.md).

Cinco comandos pueden gastar dinero, y cada uno dice cuánto cuesta, y quién cobra, antes de hacer ninguna llamada:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan, run, volume, init --site y draft pueden costar dinero y dicen primero cuánto cuestan y quién cobra. Un agente de código no gasta dinero en Treg: funciona con tu propio plan. Todos los demás comandos y todas las herramientas MCP son gratis, y max_cost limita cada escaneo.">
  </picture>
</p>

Claude es el motor por el que más cobran los rastreadores de pago. Jam lo vende como complemento. Con todos los volúmenes que
mostraba su calculadora el 26 de noviembre de 2026, la factura de Marmalade con los siete motores quedaba por debajo de lo que costaba
solo ese complemento:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="Costo mensual de hacer cada pregunta cada dos días en siete motores. 50 preguntas: Jam $282, Marmalade $66. 200 preguntas: Jam $591, Marmalade $262. 400 preguntas: Jam $1,003, Marmalade $525. En cada caso, toda la factura de Marmalade es menor que solo el complemento de Claude de Jam.">
  </picture>
</p>

## Frente a los rastreadores en la nube

Esto es lo que Jam, Peec AI, OtterlyAI y Profound indican en sus propios sitios, consultado el 26 de noviembre de 2026,
frente a Marmalade. Todos los planes y funciones, con cada producto nombrado, están en [docs/compare.md](docs/compare.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="El mismo seguimiento, al mes: Jam Starting out $144 frente a unos $4.80 con Marmalade; Peec AI Starter $95 frente a unos $7.40; OtterlyAI Standard 189 € frente a unos $26. Precios del 26 de noviembre de 2026.">
  </picture>
</p>

| | Marmalade | Los rastreadores en la nube |
| - | - | - |
| Precio | Las llamadas a la API: unos $4.80 al mes por 50 preguntas a la semana en seis motores | Una suscripción: de €29 a $974 al mes en los planes que publican, o bajo cotización |
| Tus datos | Cada respuesta, completa, en un archivo SQLite en tu máquina | En su nube |
| Claude | A precio de costo, unos 6.5 céntimos por respuesta | Un complemento, créditos triples o solo Enterprise |
| Bots de IA en tu sitio | Desde los registros de tu propio servidor, gratis | Incluido en Peec AI, OtterlyAI y Profound |
| Demanda de un tema | Volumen de búsqueda en IA, alrededor de un céntimo por actualización | Incluido en Peec AI y Profound |
| Creación de páginas | Un brief, un primer borrador si lo pides, una revisión del borrador, y tu agente abre el pull request | Jam y Profound redactan páginas por ti |
| Agentes | Servidor MCP, siete skills para agentes, plugins de Claude Code, Codex y Cursor, salida `--json`, AGENTS.md | MCP en los cuatro |
| Accesos de equipo, compras con IA | No disponible | Accesos en los cuatro; compras en Peec AI y Profound |
| Código | Código abierto, MIT | Cerrado |

## Otras herramientas de código abierto

Marmalade no es la única forma gratuita de ver qué dice la IA sobre ti.

Otros tres rastreadores que puedes alojar tú mismo:

- **[Elmo](https://github.com/elmohq/elmo)** (MIT): una aplicación web que hace cada pregunta varias veces al día y
  guarda cada respuesta en PostgreSQL. Un servicio de scraping lee las aplicaciones de ChatGPT, Gemini y Google.
- **[Limelit Open](https://github.com/limelit-co/open)** (Apache-2.0): un solo programa con un panel, un servidor MCP y
  un archivo SQLite. Empieza con una clave de API, y los scrapers añaden Copilot y las respuestas de IA de Google.
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)** (MIT): un panel, una línea de comandos y un
  servidor MCP para ChatGPT, Gemini, Google AI Mode y Perplexity, con datos recogidos a través de Bright Data. Los resultados se
  quedan en tu navegador por defecto.

Más rastreadores, y herramientas gratuitas para la parte del sitio web, están en [docs/alternatives.md](docs/alternatives.md).

## Por qué lo creé

Soy ingeniero de go-to-market. Desde hace meses, cada semana les hago a todos los grandes motores de IA
(ChatGPT, Claude, Gemini, Perplexity, Copilot y la IA de Google) las preguntas que haría un comprador, para
ver a quién nombran, qué páginas citan y de dónde viene el tráfico de la búsqueda con IA. Cada ronda me enseñó
algo, y fui mejorando el método: mejores preguntas, un criterio más estricto sobre lo que cuenta como mención y un
orden más claro de qué corregir primero.

En esos mismos meses, más empresas empezaron a vender esto como servicio y, en mi opinión, la mayoría tiene
precios fuera del alcance de una empresa joven. Sin embargo, el trabajo de fondo es un conjunto de llamadas a
la API, y en una configuración pequeña cuestan unos pocos dólares al mes, como muestra la tabla de arriba. Así
que creé Marmalade para que cueste exactamente eso. Funciona en tu máquina, guarda cada respuesta en un
archivo que puedes abrir y convierte las respuestas en una lista corta y ordenada de lo que hay que corregir.
Lo hice para los equipos que no pueden justificar un servicio de AEO caro, pero quieren hacer bien este
trabajo. Es gratis y de código abierto, y solo pagas las llamadas a la API.

Si tú también construyes sistemas de crecimiento, me gustaría saber qué sigues tú. Me encuentras en
[GitHub](https://github.com/AlexjComeau).

## Qué sale de tu máquina

Marmalade no tiene servidor propio, ni cuenta, ni telemetría. A dónde van tus preguntas depende de cómo preguntes:

- Un agente de código en tu máquina las envía a su creador (Anthropic, OpenAI o Google), con tu propia cuenta de
  ese agente. No se envía ninguna clave de Marmalade.
- Con una clave de Treg, tus preguntas, país e idioma van a Treg, que los pasa a cada motor.
- La calificación envía a Jev, a través de Treg, la pregunta, la respuesta, los nombres de las marcas y tu archivo de datos.
- `init --site` lee tu página de inicio, `volume` envía tus temas y los nombres de las marcas, y Slack, Discord o Teams
  reciben un mensaje solo si configuras un webhook.
- `draft` envía el brief de la página y tu archivo de datos a Claude a través de Treg, o a un agente de código en tu
  máquina, solo cuando lo ejecutas.
- A un motor que nombres como `api:MODEL` se le pregunta a través de un router propio, con tu clave: sus preguntas
  van a ese router y no a Treg ([cómo](docs/own-key.md)).

Todo lo demás se queda en tu máquina. La lista completa está en [SECURITY.md](SECURITY.md), y [PRIVACY.md](PRIVACY.md) es la declaración de privacidad: qué sale de tu máquina, qué se guarda y dónde.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="Tus preguntas se hacen de una de tres formas: a través de tu agente de código hasta su creador, con tu cuenta; a través de Treg hasta las apps que usan los compradores; o a través de tu propio router. Las respuestas vuelven a una base de datos local. La calificación, el volumen e init --site envían un poco más, Slack, las páginas web públicas y los registros del servidor son opcionales, y no hay servidor, cuenta ni telemetría de Marmalade.">
  </picture>
</p>

Más sobre Treg, para las respuestas propias de las apps:

- [treg.to/pricing](https://treg.to/pricing) - cuánto cuesta cada llamada
- [treg.to/docs](https://treg.to/docs) - cómo funcionan las claves y las llamadas
- [treg.to/mcp/](https://treg.to/mcp/) - todas las herramientas de Treg dentro de tu agente, más allá de estas nueve
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - la guía de Treg para el trabajo de go-to-market con estas herramientas

## FAQ

**¿Existe una alternativa gratuita y de código abierto a los rastreadores de visibilidad en IA de pago?** Sí. Marmalade
tiene licencia MIT y funciona en tu máquina sin suscripción. Solo pagas las llamadas a la API.
Hay más herramientas de código abierto en [docs/alternatives.md](docs/alternatives.md).

**¿Cuánto cuesta seguir la visibilidad de una marca en la búsqueda con IA?** Con Marmalade, nada más allá de tu plan
si usas un agente de código que ya tienes. Para las apps que usan los compradores, unos $1.12 por escaneo de 50
preguntas en seis motores: unos $4.80 al mes si es semanal, unos $34 si es diario. No hay suscripción; el costo son
las llamadas a la API, y el precio de cada escaneo se muestra antes de ejecutarlo.

**¿Qué competidores recomienda ChatGPT en lugar de nosotros?** El informe de Marmalade muestra, en cada pregunta,
qué marcas nombró cada motor. `marmalade discover` lista los nombres que los motores repiten y que aún no sigues, y
`marmalade why ID` muestra qué tienen las páginas que citan los motores y que la tuya no.

**¿Qué pasa con la comparación de costos a mayor escala?** La diferencia se reduce a medida que crece el volumen. Con 1,000
preguntas al día, la factura de la API es dinero de verdad. Todos los planes, el método y lo que obtienes al pagar
un rastreador que Marmalade no hace están en [docs/compare.md](docs/compare.md).

**¿Puedo confiar en las cifras si las respuestas de la IA cambian cada vez?** Léelas con su margen de ruido. Cada
cifra de visibilidad lleva uno, y un cambio dentro de ese margen es casualidad.

Más preguntas, incluidas las de Windows: [docs/faq.md](docs/faq.md). Cuando algo sale mal:
[docs/troubleshooting.md](docs/troubleshooting.md).

## Documentación

| Empieza aquí | Úsalo en serio | Referencia |
| - | - | - |
| [Tus primeros diez minutos](docs/quickstart.md) | [Un informe en Slack, Discord o Teams cada día](docs/slack.md), [Agency Mode](docs/agencies.md) | [Todos los comandos](docs/commands.md), [autocompletado](docs/completion.md), [las guías de tu versión](docs/docs-command.md) |
| [De una respuesta a una página](docs/next-steps.md) | [Prográmalo](docs/schedule.md), [un control en cada pull request](docs/gate.md), [una vigilancia diaria](docs/watch.md) | [Todas las claves de configuración](docs/configuration.md) |
| [FAQ](docs/faq.md) y el [glosario](docs/glossary.md) | [Úsalo desde tu agente](docs/agent.md), [añádelo a tu agente](docs/install.md), [desde Muse](docs/muse.md) | [Cómo se calculan las cifras](docs/scoring.md), [el benchmark](docs/benchmark.md) |
| [Solución de problemas](docs/troubleshooting.md) | [Cuánto cuestan los rastreadores de pago](docs/compare.md), [otras herramientas de código abierto](docs/alternatives.md) | [Motores y costos](docs/engines.md), [cómo está construido](docs/architecture.md), [qué paquetes elige la IA](docs/picks.md) |
| [Un informe de ejemplo real](examples/live-report/), [a quién nombra la IA](examples/who-gets-named/) | [IA en tu sitio](docs/traffic.md), [¿funcionó?](docs/impact.md), [un informe en el que puedes hacer clic](docs/ui.md), [los arreglos en tu código](docs/fix.md) | [El manual para agentes de IA](AGENTS.md) |
| [Añade un paquete de preguntas u otra extensión](CONTRIBUTING.md) | [La auditoría del sitio y la puntuación de preparación para la IA](docs/audit.md), [quién eres para un motor](docs/identity.md), [gemelos en Markdown](docs/twins.md) | [Las cifras de IA de Bing y de Google](docs/webmaster.md) |

## Hasta dónde llega Marmalade

Marmalade te da el plan, el brief, las instrucciones para tu agente, un primer borrador cuando lo pides y la
revisión del borrador. Tú, un redactor o tu agente termina la página, y tu agente abre un pull request solo
cuando tú lo indicas. El informe es un archivo que abres, y la programación es cron, launchd, el Programador de
tareas de Windows o una GitHub Action. `marmalade fix` escribe archivos en el repositorio de tu sitio y ahí se
detiene: no hace commit, ni push, ni despliega.

## Los archivos de un proyecto

`marmalade.toml` lista tu marca, tus competidores, tus motores y tus preguntas; cada pregunta es una entrada
`[[prompt]]`. `facts.md` guarda lo que es cierto sobre tu producto, para poder detectar una respuesta errónea.
`marmalade.db` guarda todo lo que se preguntó y respondió, y `marmalade export` lo escribe como CSV. Cualquier clave que añadas, la de Treg o la de tu
router, se guarda en `.env`.

[Inicio rápido](docs/quickstart.md) - [Solución de problemas](docs/troubleshooting.md) - [Registro de cambios](CHANGELOG.md) - [Cómo contribuir](CONTRIBUTING.md) - [Seguridad](SECURITY.md) - [Privacidad](PRIVACY.md) - Licencia MIT.
