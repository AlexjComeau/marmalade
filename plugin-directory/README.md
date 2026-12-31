# Marmalade AI Visibility

Free checks of whether AI assistants can read your site before they answer: robots.txt rules, a CDN or firewall
that turns AI crawlers away, a missing llms.txt or sitemap, pages with no text before JavaScript runs, thin pages,
and whether the home page says which company runs the site. This plugin gives Claude two skills and one command,
`/marmalade-ai-visibility:site-check`, that run the `marmalade` command line and read what it prints.

## Try it

- "Can AI crawlers read my-site.com?"
- "Does my-site.com tell AI which company it is?"
- `/marmalade-ai-visibility:site-check my-site.com`

## What it runs

Every skill and the command here run one program, `marmalade`: the command line of the open-source
`marmalade-ai` package on PyPI. Its source is in this repository, under the MIT licence. It needs Python 3.12 or
newer and nothing else: it has no dependencies. The checks this plugin runs are free and need no account and no
key.

Install it yourself before you use the plugin. Claude does not install it for you:

```bash
pipx install marmalade-ai
```

This plugin has no hooks, no scripts and no background process, and it asks for no tools to be approved
ahead of time. Every instruction in it is in this folder's files. None is fetched from anywhere.

## What it changes on your machine

Nothing unless you ask. The checks print their results. A draft, such as an llms.txt or the home page's JSON-LD,
goes into a file only when you ask for one, and Claude changes your site's code only when you ask.

## What leaves your machine

Plain web requests to the site you name. To find sites that share its name, the identity check also tries that
name at other endings (.com, .ai, .io and so on); `--no-lookups` skips that. The requests carry the address and
a User-Agent, nothing else of yours. There is no Marmalade service, no account with the authors and no
telemetry. The full list of what Marmalade sends and stores is in
[PRIVACY.md](https://github.com/AlexjComeau/marmalade/blob/main/PRIVACY.md).

## How this folder is made

The two skills are the same as in the `plugin/` folder of this repository, with a few lines left out. The command
in `commands/` is written by hand. Everything else here is derived from `plugin/` by
`scripts/plugin_directory.py`: edit `plugin/`, then run the script.
