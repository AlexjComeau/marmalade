# Marmalade in Claude's desktop app, with no terminal

Marmalade checks whether AI bots can read a site and tracks whether AI answers name a brand. The desktop bundle is one
file, ending in `.mcpb`, that adds Marmalade to Claude's desktop app on Mac or Windows. The app brings Python, so
you do not install it yourself. The first start may need an internet connection while the app fetches it.

Version 0.23.0 was installed in the app on a Mac on 29 December 2026 with its folder set by hand, where it started and
ran a site check. The start with no folder set, new in 0.23.1, has been tried outside the app only. Nothing has been
tried in the app on Windows.

## Install it

Download the file ending in `.mcpb` from the project's [GitHub release page](https://github.com/AlexjComeau/marmalade/releases/latest).
Then, in the Claude desktop app, signed in:

1. Go to **Settings > Desktop app** and select **Manage** next to **Extensions**. If your **Settings** menu has an **Extensions** row, select that row instead.
2. Drag the `.mcpb` file onto the page. Claude opens a preview of the extension.
3. Select **Install**, then confirm.

Marmalade needs no setting before it can start. When the install finishes, start a new chat and ask for a site check.
If the chat does not find Marmalade, open **Marmalade** on the Extensions page and switch it on. The app keeps it
switched off through an update if it was off before, as it was for anyone who installed 0.23.0 and set no folder.

Double-clicking the file opens the same kind of install screen. These steps are from Claude's pages on
[installing a local connector](https://claude.com/docs/connectors/custom/add-unlisted.md#install-a-local-connector-in-the-desktop-app) and on
[building bundles](https://claude.com/docs/connectors/building/mcpb.md), read on 27 December 2026.

If there is no **Extensions** in your settings, your organisation has turned extensions off. Ask whoever manages it.

A newer version does not install itself. Download the new file and install it the same way.

## Where it keeps its files

Marmalade keeps one site's project in one folder: the questions, the answers, the report and the plan. With nothing
set, that is a folder named `Marmalade` in your home folder, which it makes if it is not there: `/Users/NAME/Marmalade`
on a Mac, `C:\Users\NAME\Marmalade` on Windows.

To use another folder, open **Marmalade** on the Extensions page and set **Project folder**. Pick an empty folder, or
one that already holds a `marmalade.toml`. Use one folder for each site. Do not pick your home folder. If the folder
you set cannot be reached, Marmalade still starts and checks sites, but it cannot read your project or make one until
the folder is back.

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
