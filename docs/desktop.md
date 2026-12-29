# Marmalade in Claude's desktop app, with no terminal

Marmalade checks whether AI bots can read a site and tracks whether AI answers name a brand. The desktop bundle is one
file, ending in `.mcpb`, that adds Marmalade to Claude's desktop app on Mac or Windows. The app brings Python, so
you do not install it yourself. The first start may need an internet connection while the app fetches it.

As of 27 December 2026 the file is built to the app's published bundle format, and its server starts and lists its tools
in a test. It has not yet been installed in the app itself.

## Install it

Download the file ending in `.mcpb` from the project's [GitHub release page](https://github.com/AlexjComeau/marmalade/releases/latest).
Then, in the Claude desktop app, signed in:

1. Go to **Settings > Desktop app** and select **Manage** next to **Extensions**. If your **Settings** menu has an **Extensions** row, select that row instead.
2. Drag the `.mcpb` file onto the page. Claude opens a preview of the extension.
3. Select **Install**, then confirm.

Double-clicking the file opens the same kind of install screen. These steps are from Claude's pages on
[installing a local connector](https://claude.com/docs/connectors/custom/add-unlisted.md#install-a-local-connector-in-the-desktop-app) and on
[building bundles](https://claude.com/docs/connectors/building/mcpb.md), read on 27 December 2026.

If there is no **Extensions** in your settings, your organisation has turned extensions off. Ask whoever manages it.

A newer version does not install itself. Download the new file and install it the same way.

## Pick the folder

The install asks for one setting, **Project folder**. Marmalade keeps this site's project there: the questions, the
answers, the report and the plan. Pick an empty folder, or one that already holds a `marmalade.toml`. Use one folder
for each site. Do not pick your home folder.

## What you can ask for, free

No key is needed for any of these. Say it in your own words in a chat.

- **Check a site.** "Can AI bots read example.com?" This works before there is a project.
- **Compare sites.** "Compare example.com with these two sites." Up to five in all.
- **Check how a site names itself, or draft an `llms.txt`.** Both work on any site you name.
- **Make a project.** "Start a Marmalade project for example.com." Claude reads the home page and writes the project
  into your folder. Check the name it read, and the facts in `facts.md`.
- **Add competitors and questions.** Word each question the way a buyer would ask an AI assistant.
- **Get a first look by pasting answers.** Ask for the questions, ask each one in a new chat of an AI app (logged out
  or in a temporary chat), and paste each whole answer back. Claude stores what you paste, and should never write an
  answer for you.
- **Read the report and the plan.** The report is also saved in your folder as `marmalade-report.html`, which opens in any browser.

The site checks fetch public pages of the sites you name. With no project, they save nothing.

## What does not work here

- **Paid scans**, where Marmalade asks the AI engines your questions itself.
- **Anything else that needs a key.**

These stay in a terminal, because a key is never typed into a chat. [Install the command](quickstart.md), open a
terminal in your project folder and run `marmalade start`. It works on the same files, so what it finds is there the
next time you ask Claude.

The bundle does not change your website, publish anything, or run on a schedule.
