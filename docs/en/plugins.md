# Plugins

A plugin adds a tool to Noctule without changing the code: a JSON file (the manifest) in `noctule/plugins/<id>.json`.
Managed from the **Tools** page (install, update, enable, approve, catalog).
The easiest way: the **Add from GitHub…** button, explained step by step in [add-a-tool.md](add-a-tool.md).

## Manifest

| Field | Required | Rule |
|---|---|---|
| `id` | yes | `[a-z0-9_-]`, at most 40 characters; equal to the file name (`<id>.json`); not `state`, `catalog`, a Windows device name (`con`, `nul`, `com1`...) or the name of a built-in tool |
| `name` | yes | display name (60 characters), unique among tools |
| `description` | no | 500 characters |
| `category` | yes | an existing Noctule category or a new one (30 characters) |
| `version` | yes | text (30 characters) |
| `input` | yes | input type: `email`, `pseudo`, `phone`, `host`, `domain`, `name`, `url`... (keys of `INPUTS`) |
| `extra` | no | additional inputs (2 at most), for `{target2}`, `{target3}` |
| `folder` | no | folder in `Tools/`, relative, with no `..` or absolute path; the plugin's working folder |
| `cmd` | yes | list of strings. `cmd[0]`: `python`, a plain executable name, or a path relative to the plugin folder (interpreters and script hosts refused: `cmd`, `powershell`, `node`, `wscript`...; `.bat`, `.cmd`, `.ps1`, `.vbs`... scripts refused, including a plain name that resolves to `.cmd` at launch). Placeholders: `{target}` `{target2}` `{target3}` `{outdir}` only |
| `timeout` | no | seconds (1 to 86400); `null` = never stopped; absent = 30 min |
| `outputs` | no | among `text`, `pdf`, `csv`, `json`, `html` |
| `dependencies` | no | `{"python": ["module"], "binaries": ["program"]}` (top-level modules) |
| `install` | no | exactly one of `{"pip": "package==version"}`, `{"requirements": "requirements.txt"}`, `{"git": "https://..."}` |
| `terms` | no | terms of use (4000 characters), shown at approval |
| `source`, `license` | no | https URL of the project, license |

Unknown keys are refused. `git` only accepts `github.com`, `gitlab.com` and `codeberg.org` over https.
`git` and `requirements` require `folder`.

```json
{
  "id": "socialscan",
  "name": "Socialscan",
  "description": "Vérifie si un email est utilisé sur des services en ligne.",
  "category": "Email",
  "version": "1.4.2",
  "input": "email",
  "folder": "socialscan",
  "cmd": ["python", "-m", "socialscan", "{target}"],
  "timeout": 300,
  "outputs": ["text"],
  "dependencies": {"python": ["socialscan"], "binaries": []},
  "install": {"pip": "socialscan==1.4.2"},
  "terms": "N'utiliser que dans un cadre légal.",
  "source": "https://github.com/iojw/socialscan",
  "license": "MIT"
}
```

(In the example, `description` and `terms` are free text; they read "Checks whether an email is used on online services." and "Use only within a legal framework.")

An invalid manifest (broken JSON, file larger than 64 KB, refused field) appears in the Tools page with the status
"invalid"; "Last run" lists the errors. It is never loaded.

## Approval and state

A plugin becomes a tool of the Search page only if it is **valid, approved and enabled**.

- **Approve** shows the full manifest, the command and the terms of use. Approval records the
  sha256 of the file. If the file changes, the approval lapses: the plugin is "not approved" again.
- State is in `noctule/plugins/state.json` (ignored by git): for each tool (name for a built-in tool, `id` for
  a plugin) `enabled`, `approved_sha256`, `last_run` (date, return code, report), `last_error` (last lines of
  the output if the return code is not 0, secrets masked). Atomic write.
- **Disabling** a built-in tool hides it from the Search page (the code does not change).
- Installation and update require an approved plugin, show the **exact command** and wait for
  confirmation. They run in a thread, without a shell, output goes to the page's text area, "Cancel"
  stops the process. `git clone` never runs if the folder already exists; the update is `git pull --ff-only` from the manifest's address (not from the local origin)
  or `pip install -U`.

## Security

- No plugin code is run without a click: neither at load time nor during the dependency check
  (modules are looked up without being imported, programs are looked up in the PATH).
- An approved plugin runs code on your machine with your rights: read the command and the source before approving.
- No network request without a click and confirmation. The only exception in principle: downloading the catalog.
- Plugins are not included in "★ All tools".

## Adding a plugin

- **Add a plugin…**: choose a `.json` file. It is validated then copied to `plugins/<id>.json`, not approved.
  If the `id` already exists, Noctule asks for confirmation before replacing it (a new approval is needed).
- **Catalog…**: lists `plugins/catalog.json` (shipped: osgint, gitcolombo, Masto, Prot1ntelligence, Instaloader, Osintgram, gallery-dl,
  dnstwist, and Socialscan marked "example"; pinned pip versions, tried on 2026-12-09;
  osgint, Prot1ntelligence and Osintgram come from Git, not pinned; Osintgram not tried yet). "Add" writes the manifest,
  not approved, without downloading or running anything.
- Remote catalog: set `catalog_url` in the `[plugins]` section of `config.ini` (Settings), then
  "Download remote catalog…" (confirmation with the address). Only https addresses on
  `raw.githubusercontent.com` and `github.com` are accepted (redirects included), 1 MB at most; invalid
  entries are ignored. Empty = local catalog only.

Catalog format: `{"catalog": 1, "plugins": [{"example": true, "manifest": { ... }}]}`.
