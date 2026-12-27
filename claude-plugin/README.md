# Easy Templates for Claude

Ask Claude for a platform game or a website, and it starts from a tool that already has everything built, instead of writing it all from scratch. Claude writes one short file, the tool makes the whole project, and a test confirms that it works. It is faster, and it uses far less of your usage.

## Install

- **In the Claude app:** open **Plugins**, choose **Add > Add marketplace**, write `goncalo-floro/easy_templates`, and add **Easy Templates**.
- **In Claude Code:**

  ```
  /plugin install easytp --marketplace goncalo-floro/easy_templates
  ```

## Try asking

- "Make me a platform game in Godot about a cat on ice, with a boss at the end."
- "Make my portfolio in Portuguese and English, in Astro."
- "Make a page for our neighbourhood party on the 12th."

## Tools

| Tool | Makes | Editor in your browser |
|---|---|---|
| platformer | Platform games for Godot, Pygame, Windows and the web | [Open](https://goncalo-floro.github.io/easytp-platformer/) |
| sites | Websites in several languages, in HTML, React, Vue or Astro | [Open](https://goncalo-floro.github.io/easytp-sites/) |

New tools and new versions arrive by themselves, because the plugin reads the public list each time.

## What it runs

The plugin has one skill and one script, `scripts/easytp.mjs`. When Claude uses a tool, the script:

1. downloads the [public list of tools](https://github.com/goncalo-floro/easy-templates-tools) from GitHub with git;
2. downloads the tool you need from its own GitHub repository, at the exact commit that was reviewed for the list, and keeps it in `~/.cache/easytp`;
3. runs that tool on your computer, or in Claude's workspace, to make your project.

It sends nothing: no usage data, no files and no names. It needs [Node.js](https://nodejs.org) 20 or newer and git.

## License

MIT. Made by [Gonçalo Floro](https://github.com/goncalo-floro). Problems and ideas go to the [issues](https://github.com/goncalo-floro/easy_templates/issues).
