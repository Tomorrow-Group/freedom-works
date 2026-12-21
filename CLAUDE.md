# Freedom Works website: instructions for Claude

This repository is the freedom.works website. Read this file before changing anything. The people asking you for changes are usually not developers, so explain what you did in plain English and show them where to check it.

## How the site works

- `build.py` (Python) turns the files in `src/` and `site/assets/` into the plain HTML pages in `site/`.
- Netlify hosts the site. Every push to `main` is built and published within a minute or two. A pull request gets its own Deploy Preview address instead, which Google does not index.
- If a Netlify build fails, the previous version stays live. Nothing breaks for visitors, but the change does not appear either.

## The rules

1. **Work on a branch and open a pull request.** Give the person the Deploy Preview link so they can check the change before it goes live. Merge to `main` only when they say so. A one-word typo fix straight to `main` is fine if they ask for it.
2. **Never edit the HTML in `site/`.** It is generated and the next build overwrites it. Edit the source listed below. Files in `site/assets/` (images, films, fonts, logos) are source files and can be added or replaced.
3. **Build and check before every push:**
   ```
   pip install -r requirements.txt
   python3 build.py
   python3 qa.py
   ```
   `qa.py` must report no errors. Fix every error it raises. Warnings are allowed, but mention new ones.
4. **Use Python 3.11.** Netlify builds with 3.11. Inside f-string expressions, do not reuse the f-string's own quote character and do not use backslashes: both work on newer Python and fail on 3.11.
5. **Do not invent facts.** Client results, figures, quotes, awards and names must come from the person asking or from copy already on the site. Case study numbers have been cleared with clients; do not add or change one without the person confirming it is cleared.
6. **Do not touch** domains, DNS, email settings, the canonical domain (`https://freedom.works`), the `STAGING` logic, the analytics and cookie set-up, or the Netlify site name. These are explained below.

## Where things live

| What | File |
|---|---|
| Page copy, case studies, quotes, services, navigation, footer, SEO titles | `build.py` |
| Service pages (19 pages under /services/) | `src/service_pages.py` |
| Homepage hero and Explore list | `src/home-main.html` |
| Design: colours, type, layout, components | `src/site.css` |
| Motion, header and menu behaviour, HubSpot form, click tracking | `src/flourish.js` |
| WebGL effects (red flow, ripple, footer wordmark) | `src/shaders.js` |
| Thinking articles (one Markdown file each) | `src/thinking/*.md` |
| New Thinking posts from Substack, added every morning | `import_substack.py`, run by `.github/workflows/substack-import.yml` |
| Named authors on articles (everything else shows "Freedom Works") | `src/confirmed_authors.json` |
| Policies (privacy, cookies, terms, modern slavery, diversity and inclusion) | `src/legal/*.md` |
| Redirects and short links | `NETLIFY_REDIRECTS` in `build.py` (it writes `site/_redirects`) |
| Images, films, fonts, logos | `site/assets/` |
| Netlify build settings and caching | `netlify.toml` |

`HANDOVER.md` holds the technical history (analytics, SEO, performance and policy decisions). `WEBSITE-HANDOVER.md` is the plain-English guide for the team.

## Writing on the site

- UK English. The company is "Freedom Works" in running copy (two words). "Culture3" is one word; it is Freedom Works' Culture Lab.
- The old brands are described as "The Liberty Guild is now part of Freedom Works" and "Culture3 is now part of Freedom Works". Never strike through the old name and never say "acquired" or "bought": Tomorrow bought The Liberty Guild's assets, and the wording was agreed with care.
- Jon Williams has final say on copy.
- The page titles in `SEO_TITLES` were supplied by the SEO lead and are used exactly as written. Change them only on her instruction. Do not add keywords to H1 headings or body copy for SEO.
- Every image needs alt text. Decorative images use `alt=""`.

## Common jobs

**Edit copy.** Search `build.py`, `src/service_pages.py` and `src/home-main.html` for the current wording, change it, build, check.

**New Thinking articles arrive from Substack by themselves.** Every morning at 07:17 UTC a GitHub Action runs `import_substack.py`. It reads the Substack feed (`https://freedomworkings.substack.com/feed`, or the `SUBSTACK_FEED` environment variable), saves each post dated on or after the newest article already on the site as `src/thinking/<slug>.md`, copies its images, builds the site, runs `qa.py`, and only then commits the new files. That commit makes Netlify publish them. It never edits or deletes an existing article, and it skips paid-only posts.

- To publish a new Substack post straight away: GitHub, Actions, "Import new Substack posts", Run workflow.
- Imported posts are credited to "Freedom Works". To name the author, add `["<slug>", "<name>"]` to `src/confirmed_authors.json`.
- The topic is guessed from the title and subtitle. If it's wrong, change the `tag:` line in the article's file (keys are in `TAGS` in `build.py`).
- The repository is public, so GitHub switches the schedule off after 60 days with no commits. Re-enable it under Actions, "Import new Substack posts", Enable workflow.
- If the Action fails, open its log. The usual cause is a link in the post to a freedom.works page that doesn't exist; `qa.py` names it.

**Add a Thinking article that isn't on Substack.** Add `src/thinking/<slug>.md` with this front matter, copying an existing article:
```
---
title: "..."
description: "One or two sentences, under 160 characters."
date: "YYYY-MM-DD"
author: "Freedom Works"
slug: "<slug>"
category: "thinking"
tag: "ai-and-creativity"      # or on-the-model, talent-and-work, culture-and-ads, purpose (see TAGS in build.py)
originalUrl: ""
originalPublisher: "Freedom Works"
---
```
Images: put a Markdown image near the top. `fetch_thinking_images.py` copies it into `src/thinking-img/` on the next build. Articles that name a client with a case study link to it automatically (`CASE_LINKS` in `build.py`).

**Add or change a case study.** Each one is an entry in `PROJECTS` in `build.py` (client, campaign, Vimeo ID, poster and loop names, results) with longer copy in `CASE_COPY`. Films stream from Vimeo; short loops and posters go in `site/assets/film/` and `site/assets/media/`. Copy an existing entry, keep image sizes and formats the same.

**Change the leadership team.** Leader rows are written in `page_agency()` in `build.py`. Photos are in `site/assets/media/team/` as 600px WebP. Roles used on article bylines are in `AUTHOR_ROLE`.

**Add a short link or redirect.** Add a line to `NETLIFY_REDIRECTS` in `build.py`. Use `301` for pages that have moved for good and `302` for short links to documents and forms, so the destination can change later. Rules for the old domains (thelibertyguild.com, culture3.com) end in `!` and must sit above that domain's catch-all `/*` rule.

**Change a policy.** Edit the Markdown in `src/legal/`. Policy wording is reviewed by the operations and legal team before it goes live, so open a pull request and do not merge it yourself.

**Undo a change.** Revert the commit and push. Or, faster, in Netlify: Deploys, pick the last good deploy, Publish deploy. That restores the live site in seconds while the code is fixed.

## Settings you should know about (and leave alone)

| Setting | Where | What it does |
|---|---|---|
| `STAGING=1` | Netlify environment variable | Hides every page from Google (noindex, and robots.txt blocks all). Must not be set on the live site. |
| `GTM_ID` | code default `GTM-5326PCK7` | Google Tag Manager, which loads GA4. Braidr manages the container. `off` disables it. |
| `COOKIEBOT_ID` | code default | Cookiebot consent banner. Consent Mode v2 defaults load before GTM. |
| `VIDEO_CDN` | not set | Optional Bunny CDN for the self-hosted clips. |
| Click events | `src/flourish.js` and `data-cta` attributes | `fw_cta_click`, `fw_email_click`, `fw_form_submitted`, `fw_video_play`, `fw_share`, `fw_rebrand_note_*`, `fw_c3_note_*`. Keep the names. Tell Braidr if you add or rename one. |
| HubSpot form | `HS_PORTAL`, `HS_FORM` in `build.py` | The enquiry form on Contact and elsewhere. |
| Netlify site name | `freedomworksstaging` | The www record in DNS points at `freedomworksstaging.netlify.app`. Renaming the Netlify site breaks www. |

DNS for freedom.works, thelibertyguild.com and culture3.com sits in Tomorrow's GoDaddy account and is changed only by Tomorrow's IT. Email runs on Google Workspace through the same domains: never suggest changes to MX, SPF, DKIM, DMARC or NS records.

## When you finish

Tell the person, in plain English: what changed, which files, what `qa.py` reported, and the Deploy Preview link. If the change touches copy, list the before and after wording.
