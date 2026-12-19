# WordPress.org right now

What a triage agent needs to know that no single ticket says. As of December 2026. Inferred from the casebook's 2024–26 decisions and confirmed where noted; lines marked *(confirm)* are still guesses. Update this file when something here changes. It is the one place where "now" lives.

## Retired or frozen: don't polish

- **Codex:** deprecated, no code or layout fixes; content moves to HelpHub and the handbooks (trac-7029, trac-7256).
- **Swag store (mercantile.wordpress.org):** closed, development ceased (trac-7684).
- **Pages still on pre-redesign themes:** migrate them to the new theme instead of patching the old one (gh-wporg-main-2022-472).
- **Matrix:** paused (post-meta-29991-1). *(confirm current status)*
- **Tide:** the Plugin Directory stopped sending plugins to Tide in [14410] (April 2025). Don't route performance or compatibility scoring through it; Plugin Check is where automated checks live.
- **HelpScout:** mailboxes are moving to FreeScout, which maps contacts to WordPress.org accounts (trac-8051). Don't build new HelpScout integrations.

## Recently rebuilt: report against the new version

- **WordCamp and meetups → WordPress Groups on GatherPress** (2026): recurring events, reminders and member tools are built on GatherPress (gh-wordcamp.org-1081, gh-wordcamp.org-2479). *(confirm scope and timeline)*
- **Redesigned in 2022–24:** home and main pages, News, Developer Hub, Showcase, Theme Directory, Pattern Directory, Photo Directory (refresh December 2024), Plugin Directory, Make (wporg-make-2024), and HelpHub at /documentation, with advanced content moved to the Advanced Administration handbook.
- **Trac 1.6** (July 2026, [14961]): new notification code; the template filter that added `rel="nofollow"` server-side was dropped, so wp-trac.js now adds it client-side (trac-4950, open).
- **Slack sign-in** goes through WordPress.org SSO (trac-8057).

## In progress: don't polish what's being replaced

- **WordPress.tv:** a new theme, wptv-27, has been in the repository since November 2026, with a curated Featured videos section, and will replace wptv2. It isn't live yet. Layout and display requests on the old theme fall under principle 4 (found during triage, December 2026).
- Nothing else is being redesigned or retired as far as the tickets show.

## Where a decision is already being made

Point related requests here instead of deciding them again.

- **Plugin stats for authors:** trac-6511 (project lead commented July 2026). trac-2565 is the older ticket for the same request.
- **Editing and threading reviews:** trac-7064 (high priority; trac-3505 and trac-6865 closed into it).
- **Plugin search scoring:** trac-8225 and trac-8298, under the Improved Search milestone.

## Whose code is it

| Area | WordPress.org code (Meta) | Upstream: report there |
| --- | --- | --- |
| translate.wordpress.org | wporg-gp-* plugins and the translate theme. wporg-gp-customizations replaces many GlotPress templates and the editor JS, so check there before calling something upstream (trac-6006: the editor-only Discard link is WordPress.org's template) | GlotPress core: generic editor, warnings, import behavior (trac-8514, trac-6441) |
| Support Forums | support theme and forum plugins | bbPress: capabilities, canonical redirects, counting at scale (trac-7612, trac-7624, trac-5322) |
| Make / P2 | Make theme, wporg-make plugins | o2 (trac-6602, trac-3743, trac-3445) |
| Trac | WordPress.org templates, Trac Watcher, Slack routing | Trac itself (trac-7461, trac-6564) |
| Blocks on any site | wporg-mu-plugins blocks, site themes | Gutenberg and core blocks (gh-wporg-mu-plugins-598) |
| Pattern Directory, wordcamp.org, wporg-* sites | their GitHub repositories: file issues there (trac-7949) | |
| Meetings calendar | | WordPress/meeting-calendar on GitHub (trac-5140) |
| Openverse stats | | their repo (trac-8167) |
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
