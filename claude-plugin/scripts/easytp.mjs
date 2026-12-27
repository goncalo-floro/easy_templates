#!/usr/bin/env node
// Runs an Easy Templates tool. Usage: node easytp.mjs list | <tool> <arguments of the tool>
// The tools live in their own GitHub repositories. The public list says which commit of each one was reviewed,
// and only that commit is ever downloaded and run. Nothing is sent anywhere.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const LIST = 'goncalo-floro/easy-templates-tools';
const CACHE = path.join(process.env.XDG_CACHE_HOME || path.join(os.homedir(), '.cache'), 'easytp');
const stop = text => { console.error(text); process.exit(1); };

function git(folder, ...args) {
    const result = spawnSync('git', ['-C', folder, ...args], { encoding: 'utf8', env: { ...process.env, GIT_TERMINAL_PROMPT: '0' } });
    if (result.error) stop('This needs git. Install it from https://git-scm.com');
    return result.status === 0 ? '' : result.stderr.trim() || 'git failed';
}
/** Brings one commit, tag or branch of a public GitHub repository into a folder. Returns the error, or nothing. */
function bring(repo, ref, folder) {
    mkdirSync(folder, { recursive: true });
    return (existsSync(path.join(folder, '.git')) ? '' : git(folder, 'init', '-q'))
        || git(folder, 'fetch', '-q', '--depth', '1', `https://github.com/${repo}.git`, ref)
        || git(folder, 'checkout', '-q', '-f', 'FETCH_HEAD');
}
function tools() {
    const folder = path.join(CACHE, 'list'), file = path.join(folder, 'tools.json'), problem = bring(LIST, 'HEAD', folder);
    if (problem && !existsSync(file)) stop(`Can't reach GitHub to read the list of tools: ${problem}`);
    return JSON.parse(readFileSync(file, 'utf8')); // offline, the last list still works
}

const [command = 'list', ...rest] = process.argv.slice(2), all = tools();
if (command === 'list') {
    for (const [id, tool] of Object.entries(all)) console.log(`${id} ${tool.version}: ${tool.description.en ?? tool.description}\n  https://github.com/${tool.repo}`);
} else {
    const tool = Object.hasOwn(all, command) ? all[command] : stop(`There is no tool called “${command}”. There are: ${Object.keys(all).join(', ')}`);
    if (!/^[\w.-]+\/[\w.-]+$/.test(tool.repo) || !/^[0-9a-f]{40}$/.test(tool.ref)) stop('The list of tools is damaged.');
    const folder = path.join(CACHE, `${command}-${tool.ref.slice(0, 12)}`), done = path.join(folder, 'tool.json');
    if (!existsSync(done)) {
        const problem = bring(tool.repo, tool.ref, folder);
        if (problem) { rmSync(folder, { recursive: true, force: true }); stop(`Can't download ${command}: ${problem}`); }
    }
    const info = path.join(folder, 'package.json'), bin = existsSync(info) && Object.values(JSON.parse(readFileSync(info, 'utf8')).bin ?? {})[0];
    if (!bin) stop(`${command} has no command of its own. Use it in the Easy Templates app: https://goncalo-floro.github.io/easy_templates/`);
    process.exit(spawnSync(process.execPath, [path.join(folder, bin), ...rest], { stdio: 'inherit' }).status ?? 1);
}
