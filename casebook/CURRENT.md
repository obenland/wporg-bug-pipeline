# WordPress.org right now

What a triage agent needs to know that no single ticket says. As of December 2026. Inferred from the casebook's 2024–26 decisions and confirmed where noted; lines marked *(confirm)* are still guesses. Update this file when something here changes. It is the one place where "now" lives.

## Retired or frozen: don't polish

- **Codex:** deprecated, no code or layout fixes; content moves to HelpHub and the handbooks (trac-7029, trac-7256).
- **Swag store (mercantile.wordpress.org):** closed, development ceased (trac-7684).
- **Pages still on pre-redesign themes:** migrate them to the new theme instead of patching the old one (gh-wporg-main-2022-472).
- **Matrix:** paused (post-meta-29991-1). *(confirm current status)*

## Recently rebuilt: report against the new version

- **WordCamp and meetups → WordPress Groups on GatherPress** (2026): recurring events, reminders and member tools are built on GatherPress (gh-wordcamp.org-1081, gh-wordcamp.org-2479). *(confirm scope and timeline)*
- **Redesigned in 2022–24:** home and main pages, News, Developer Hub, Showcase, Theme Directory, Pattern Directory, Photo Directory (refresh December 2024), Plugin Directory, Make (wporg-make-2024), and HelpHub at /documentation, with advanced content moved to the Advanced Administration handbook.
- **In progress or next: none** (confirmed December 2026). No site is being redesigned or retired, so "wait for the redesign" (principle 4) doesn't apply right now: judge requests against the current sites.

## Whose code is it

| Area | WordPress.org code (Meta) | Upstream: report there |
| --- | --- | --- |
| translate.wordpress.org | wporg-gp-* plugins and the translate theme | GlotPress core: generic editor, warnings, import behavior (trac-8514, trac-6441) |
| Support Forums | support theme and forum plugins | bbPress: capabilities, canonical redirects, counting at scale (trac-7612, trac-7624, trac-5322) |
| Make / P2 | Make theme, wporg-make plugins | o2 (trac-6602, trac-3743, trac-3445) |
| Trac | WordPress.org templates, Trac Watcher, Slack routing | Trac itself (trac-7461, trac-6564) |
| Blocks on any site | wporg-mu-plugins blocks, site themes | Gutenberg and core blocks (gh-wporg-mu-plugins-598) |
| Pattern Directory, wordcamp.org, wporg-* sites | their GitHub repositories: file issues there (trac-7949) | |
| Meetings calendar, Openverse stats | | their plugin or repo (trac-6867, trac-8167) |
| APIs | api.wordpress.org | core decides what core needs (trac-2909) |

Some fixes land in the private dotorg repository and leave no public commit.

## Who decides now

Most frequent deciders on tickets closed since mid-2024. This is history, not an org chart. *(confirm, and add who owns policy for each area)*

| Area | People |
| --- | --- |
| Plugin Directory | dd32, obenland |
| Support Forums | obenland, dd32, Clorith |
| Translate | obenland, Amieiro, dd32, ocean90 |
| Profiles | dd32, yani.iliev, obenland |
| Make / P2, Trac, General | obenland, dd32 |
| wordcamp.org and Groups | bor0, obenland, dd32, pkevan |
| Theme, Pattern, Photo Directory, main site, mu-plugins | ryelle, with obenland, dd32, fcoveram, jasmussen |
| Photo Directory moderation | coffee2code |
| Five for the Future | obenland, ryelle, pkevan, fcoveram |

## Recent policy changes the older cases predate

- **Profile badges** now include program and education roles such as Campus Connect and Credits (trac-8068, trac-8318), not only direct project contribution as trac-6938 said. There is no written rule for which programs qualify, so treat a new badge request as **needs a decision** for the team that runs the program, and don't apply trac-6938 as settled.
- **Plugin security:** automated security review on every release, with high-risk releases blocked (post-plugins-5125-1); Plugin Check runs on updates (trac-8018); committer changes need a recent two-factor check (trac-5744).

## Not run by Meta

- **Slack and other communication tools:** ask in the #meta channel on Slack.
- **Servers and infrastructure:** the Systems team, at make.wordpress.org/systems.
- *(fill in others as they come up: mailing lists, status.wordpress.org, jobs.wordpress.net)*
