# Add a tool yourself

Noctule can run an OSINT tool that is not in its list. You only describe the tool: where to find it, which section it goes in, what it takes as input and how to run it. This description is called a **plugin**.

You don't need to change Noctule's code.

## Easy way: from GitHub

1. Open the **Tools** page (Analysis menu).
2. Click **Add from GitHub…**.
3. Fill in the form:
   - **Repository address**: for example `https://github.com/owner/project`. GitLab and Codeberg work too.
   - **Display name**: the name shown in lists. Empty = the repository name.
   - **Section**: where the tool appears (Email, Username, Phone...). Type a new name to create a section.
   - **Input type**: what the tool expects (an email, a username, a domain...). Noctule checks the input before running.
   - **Command**: the command from the tool's README, with `{target}` in place of the target.
   - **Description**: optional, one sentence about what the tool does.
4. Click **Add**. The tool appears in the list as "not approved". Nothing is downloaded yet.
5. Select it, then click **Approve**. Noctule shows the exact command: read it.
6. Click **Install**. Noctule copies the repository into `Tools/<repository name>` (`git clone`, Git must be installed).
7. If the tool needs Python libraries (a `requirements.txt` file in the repository), install them once: **Open folder**, then in a terminal opened in that folder: `python -m pip install -r requirements.txt`.
8. Click **Check**, then **Use**: the tool opens in the Search page, ready to run.

## Writing the command

Take the command from the tool's README and replace the target with `{target}`.

- README: `python main.py jdoe@mail.com` → command: `python main.py {target}`
- README: `python -m mytool --user jdoe` → command: `python -m mytool --user {target}`
- README: `python scan.py -t jdoe -o report.json` → command: `python scan.py -t {target} -o {outdir}/report.json`

Available markers:

- `{target}`: the target you type. **Required.**
- `{outdir}`: the reports folder, if the tool writes a file.

Rules:

- The command runs in the tool's folder (`Tools/<repository name>`).
- The first word must be `python`, an installed program (for example `nmap`) or a path inside the tool's folder.
- Separate folders with `/`, not `\`. Put quotes around an argument that contains spaces.
- For your safety, Noctule refuses `.bat`, `.cmd`, `.ps1` scripts and interpreters such as `cmd` or `powershell`.

## Full example

For Socialscan, which checks whether an email is used on online services:

- Repository address: `https://github.com/iojw/socialscan`
- Display name: `Socialscan`
- Section: `Email`
- Input type: `Email`
- Command: `python -m socialscan {target}`

Then Approve, Install, and in the tool's folder: `python -m pip install .`

## Editing or removing an added tool

The plugin is a text file: `plugins/<id>.json`. **Open folder** in the Tools page takes you there.

- To edit it, edit the file. The approval is dropped: approve it again.
- To remove it, delete the file, then the `Tools/<repository name>` folder if you no longer want it.

## Advanced way: write the file yourself

For a tool installed with `pip`, a time limit, several inputs or terms of use to display, write the JSON file yourself. Then use **Add a plugin…**. Every field is described in [plugins.md](plugins.md).

```json
{
  "id": "socialscan",
  "name": "Socialscan",
  "category": "Email",
  "version": "1.4.2",
  "input": "email",
  "cmd": ["python", "-m", "socialscan", "{target}"],
  "install": {"pip": "socialscan==1.4.2"},
  "source": "https://github.com/iojw/socialscan"
}
```

## If it doesn't work

- **"not approved"**: select the tool, then click **Approve**.
- **"not found"** after Install: does the `Tools/<repository name>` folder exist? Is Git installed?
- **The tool crashes when run**: **Last run** shows the last error lines. Usually a library is missing (see step 7) or the command doesn't match the README.
- **The tool isn't in "★ All tools"**: that's expected, plugins run one at a time.

## Reminder

An approved plugin runs code on your computer with your rights. Only add tools whose source you know. Respect the tool's licence and the terms of the sites it queries (see [LEGAL.md](../LEGAL.md)).
