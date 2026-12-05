# Quick start

Goal: run a first investigation in a few minutes. Noctule must already be installed ([Windows](installation/windows.md), [Linux](installation/linux.md), [macOS](installation/macos.md)). The interface language is chosen in **Settings**.

The screenshots in this guide are real but use sample data (`example.com`, `example.org`, `203.0.113.x`, `demo_user`). They may show the French interface.

**Golden rule: only use targets that belong to you or for which you have explicit authorization.** Noctule asks you when each investigation is created and records your answer.

## 1. Open Noctule

The "Noctule" Desktop shortcut, `launcher\Noctule.bat` (Windows), `launcher/Noctule.command` (macOS) or "Noctule" in the applications menu (Linux). On first launch a 3-step guide (type a target in the search bar, read the accounts found, Graph then Report) appears; you can reopen it with the "Getting started guide" button on the dashboard.

![Noctule dashboard](../images/dashboard.png)

The left menu gives access to every page: Dashboard, Investigations, Entity Graph, Search, quick links (Email, Phone, Domain / Web, IP / Network, Dark web), Enrichment, Tools, Reports, Local AI, AI Assistant, Settings.

## 2. Create an investigation

An investigation groups everything about a target: timeline, results, entities, reports. Two ways to create one:

- **Investigations** page > **New**;
- or simply run a tool on a target: Noctule creates the investigation and asks you to **confirm the legal framework**. Your answer is recorded in the timeline.

![Investigations page](../images/investigations.png)

## 3. Choose an authorized target

A target can be a domain (`example.com`), a username (`demo_user`), an email, a phone number, an IP address. For a first try, use your own domain or username. Noctule validates the format you enter according to the tool type.

## 4. Select a category

**Search** page (or a quick link in the menu: Email, Phone, Domain / Web, IP / Network, Dark web). The "Use case" column lists the categories: Email, Username, First / last name, Social networks, Phone, Domain / Web, Network, Dark web, Libraries.

## 5. Run a tool

Pick a tool in the "Tool" column, enter the target, check the command preview (secrets are masked), click **Run**. Output appears live; **Stop** kills the tool and all its subprocesses. The "★ All tools" entry runs every tool of the section one after the other.

A missing tool shows as not installed: go to the **Tools** page, or use the "Install dependencies" button.

## 6. Review the results

- "Accounts / profiles found" area: double-click to open in the browser.
- Investigation sheet: Timeline, Results (deduplicated, with the tools that found them) and Reports tabs.
- One PDF per run is stored in `Reports/<target>/`; **Reports folder** opens it.

## 7. Enrich the information

**Enrichment** page: enter the target, **Analyze**, tick the sources you want, **Run**. Only public sources are queried (DNS, RDAP, certificates, archives...), with no scanning, after your confirmation. Results feed the graph. This step needs Internet.

## 8. Explore the entity graph

**Entity Graph** page: click **Add found profiles** to import the profiles from the tools, then explore. Three confidence levels always stay distinct: green = verified fact, orange = possible match, purple = hypothesis to verify. Each relation keeps its origin, source, date, confidence and justification.

![Entity graph](../images/graph.png)

## 9. Use the AI assistant (optional)

AI is off by default. To enable it without sending anything outside: **Local AI** page (see [Local AI](installation/local-ai.md)). Then, on the **AI Assistant** page: chat, suggestions (to validate before they enter the graph), batch analysis. Automatic correlations work without AI. With an external AI, Noctule shows what will be sent and asks for confirmation every time.

## 10. Generate a report

**Reports** page: choose the format (PDF, HTML, JSON, CSV) and the template (Full, Summary, Technical), click **Generate**. Secrets from `config.ini` are masked and hypotheses stay separate from facts.

![Reports page](../images/reports.png)

## What next

- Back up an investigation: the "Export (JSON)" button ([FAQ](FAQ.md#how-do-i-back-up-an-investigation)).
- A problem: [FAQ and troubleshooting](FAQ.md).
- Extend Noctule with a tool: [plugins](plugins.md).
