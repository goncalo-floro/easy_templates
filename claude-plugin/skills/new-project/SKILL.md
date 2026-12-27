---
name: new-project
description: Use when someone wants a new platform game (Godot, Pygame, Windows or web), a new website, portfolio, landing page or event page (HTML, React, Vue or Astro, in one or more languages), or any other project that an Easy Templates tool can start.
---

# Start from a tool, not from scratch

Each Easy Templates tool turns one short JSON file into a complete, tested project. Write only that file. It takes a fraction of the text, and menus, physics, layout, languages, tests and publishing come ready.

`EASYTP` below stands for `node "${CLAUDE_PLUGIN_ROOT}/scripts/easytp.mjs"`. It needs Node.js 20 or newer, and git.

## Steps

1. `EASYTP list` shows the tools and what each one makes. If none fits, build the project normally and say so in one sentence.
2. `EASYTP <tool> help` prints the format of its file. Read it once, instead of reading the tool's code.
3. Write the file with only what differs from the example. Use what the person told you. Never invent testimonials, clients, prices or numbers: leave that part out, or ask.
4. `EASYTP <tool> check <file>` lists every mistake with where it is, and gives warnings. Fix the mistakes. Look at the warnings: an unreachable place in a game, or a text that isn't translated, is usually a real problem.
5. `EASYTP <tool> new <file> [folder] --base <base>` makes the project. The bases are in the help. If the person didn't choose one, pick the simplest that does the job and say which.
6. In the new project, read `AGENTS.md`. It says where each thing is and how to test. Run that test.
7. Tell the person how to open it, in one or two sentences.

## Changing it later

Change the JSON file that is inside the project, not the files made from it, and follow `AGENTS.md`. Write code only for what the file can't describe.

## If something fails

- **Can't reach GitHub:** the tools are downloaded from there the first time. Say so, and offer the websites, which need nothing installed: `EASYTP list` gives each repository, and its README links to the site.
- **People who prefer the mouse:** every tool also has a visual editor in that same site, and it opens the JSON file from the project.
