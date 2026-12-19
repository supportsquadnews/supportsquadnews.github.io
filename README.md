# Support Squad News

A bilingual, static technology news reader for the Support Squad Discord community. **Your PC Crew, Always on Duty.**

The reader is public by design once deployed. It has no accounts, database, runtime translation service, analytics or server process. This package starts with publishing and Discord delivery off. The source includes a real, time-limited news snapshot. Stories disappear after seven days even when automation is off.

## Run locally

Use Node 22.18.0 with npm and Python 3.12. The model downloader uses the curl executable bundled with modern Windows and GitHub’s Ubuntu runners. On other systems install curl if it is absent. Work from the folder containing this file. For a quick look at the bundled snapshot, run `npm ci` and `npm run dev`, then open the address Vite prints. A browser needs an HTTP origin to read the JSON file.

For a full refresh and production preview on Windows PowerShell, run the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pipeline.news refresh
.\.venv\Scripts\python.exe -m pipeline.news validate
npm ci
npm run build
npm run preview -- --host 127.0.0.1
```

On Linux or macOS use `python3.12 -m venv .venv`, then `source .venv/bin/activate` and use `python` for the commands below. On Windows substitute `.\.venv\Scripts\python.exe` for `python` if the environment is inactive. No environment variables or credentials are needed for a local refresh. The first translation downloads roughly 484 MB of public model files to the ignored `.model/big/` folder. They stay out of Git, the Pages output and the source ZIP.

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the local React development server |
| `python -m pipeline.news refresh` | Collect, translate, prune, validate and replace the active snapshot if changed |
| `python -m pipeline.news prune` | Remove expired and disabled-source stories offline |
| `python -m pipeline.news validate` | Fail if any record is invalid, expired or exceeds limits |
| `python -m pipeline.translate` | Run a real, three-headline CPU translation check |
| `python -m unittest discover -s tests -v` | Test the pipeline and fake Discord sender offline |
| `npm run build` | Type-check and build the relative-path production site in `dist/` |
| `npx playwright install chromium --only-shell` | Install the headless test browser once |
| `npm test` | Test the built site on loopback port 4176. Run the build first |

The local production server serves a copy in `dist/`. Rebuild after changing news. Use only one local writer at a time.

## How it works

1. `pipeline/core.py` requests the configured RSS and Atom XML with four workers, 12-second socket timeouts, one retry, a 3 MB response cap and at most 100 entries per source. Redirects, DTDs and unauthorized hosts are rejected. Only configured feed URLs are requested. Article links and embedded instructions never drive the pipeline.
2. The parser requires a publication date with timezone, a usable headline, a short description and a direct HTTPS article URL on the publisher’s host. It removes markup, scripts and directional controls, and skips promotions and unsupported records. Short excerpts come from the feed. Full articles and publisher images are never saved.
3. Topic rules consider the title first and then the description. An optional fallback applies to specialist feeds. Categories map to AI, cybersecurity, programming and software development, data science, hardware and PC technology, and gaming and general technology.
4. `pipeline/news.py` merges unexpired articles with candidates. Relevance rewards source authority, topical matches and complete summaries. A recency bonus of up to 37 points declines linearly over seven days. The persisted relevance score excludes this changing bonus so the clock alone never creates a commit.
5. Stable IDs use a canonical URL without tracking parameters. The source link keeps the original query. Synonym groups, word overlap, version checks and nearby mentions of the same named product approximate event matching. This heuristic can merge distinct coverage or miss paraphrases. Higher-ranked eligible records win. Translation is lazy and a failed candidate leaves room for the next one.
6. Validation combines `config/news.schema.json` and cross-record checks for IDs, dates, hosts, licenses, uniqueness, five articles per category and 30 overall. Each expires exactly 168 hours after original publication. Expiry is checked again immediately before writing. The writer flushes a temporary sibling file and atomically replaces `public/news.json`. A failed feed leaves its still-valid items eligible. If every item ages out, an empty list is correct.
7. The React reader loads JSON on entry and every 15 minutes. It also checks expiry at the next deadline and on returning to the tab. Its timestamp represents the last meaningful snapshot change. The reader defaults to browser Arabic or English for other locales and follows the OS color scheme. Only manual language, theme and saved article IDs are stored locally. Saved IDs expire with articles.
8. GitHub Actions optionally commits the one snapshot, builds the static site and sends one daily Discord digest. No separate news archive exists. Earlier snapshots can still exist in normal Git history. The seven-day guarantee applies to active data and display.

## Sources and permitted reuse

The six official endpoints in [feeds.json](config/feeds.json) responded during the local check on 19 December 2026. All 17 selected article links also returned HTTP 200. The table covers original text under the linked publisher policies. Individual exceptions, marks, external quotations and third-party media can carry other terms. Check exceptions when adding feeds or if a publisher changes policy. An available RSS URL alone does not grant translation rights.

| Source and scope | Reuse basis |
| --- | --- |
| [Chrome for Developers](https://developer.chrome.com/blog/feed.xml) · browser and graphics updates | [Google developer policies](https://developers.google.com/terms/site-policies), CC BY 4.0 on covered pages |
| [It’s FOSS](https://itsfoss.com/news/rss/) · open source and desktop news | [Attribution, linking and translation](https://itsfoss.com/copyright/), CC BY-SA 4.0 |
| [Kubernetes](https://kubernetes.io/feed.xml) · engineering and security | [Website license](https://github.com/kubernetes/website/blob/main/LICENSE), CC BY 4.0 |
| [EFF](https://www.eff.org/rss/updates.xml) · privacy and technology | [Original material](https://www.eff.org/copyright), CC BY 4.0 unless otherwise indicated |
| [Our World in Data](https://ourworldindata.org/atom.xml) · data and research | [Reuse and translation](https://ourworldindata.org/how-to-use-our-world-in-data), CC BY 4.0 for original writing |
| [Fedora Magazine](https://fedoramagazine.org/feed/) · Linux and PC software | [Terms and exceptions](https://fedoramagazine.org/terms-and-conditions/), CC BY-SA 4.0 for covered content |

Excerpts are shortened. Support Squad produces unofficial Arabic adaptations without publisher or author endorsement. Adapted article text uses the source license linked with each story, including [share-alike](https://creativecommons.org/licenses/by-sa/4.0/) where required. See also [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Author metadata comes from the feed when available. The reader can show fewer than five items, particularly for PC hardware and gaming. Several proposed outlets were excluded because no clear translation grant was established. For example, [TechCrunch’s RSS terms](https://techcrunch.com/rss-terms-of-use/) prohibit modifying feed content.

To add a source, verify its license covers excerpts, translation, linking and community distribution. Set a unique `name`, direct HTTPS `url`, exact `host`, documented `terms`, `license` of `by` or `by-sa`, `authority` from 1 to 10 and `fallback` of null or a category ID. Use null for mixed-topic publishers. For removal set `"enabled": false`, run prune and validate, then remove the configuration after its rows disappear. Adjust `TOPICS` and `NOISE` in the Python core. Keep all category IDs in sync with the schema, React labels, illustration CSS and digest dictionary.

## Translation and artwork

The default engine uses [Helsinki-NLP OPUS-MT TC Big English–Arabic](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-ar) and its [CTranslate2 conversion](https://huggingface.co/ai-path/opus-mt-tc-big-en-ar-ct2), CC BY 4.0. The Python code pins both revisions and verifies file digests in `config/model.json`. CTranslate2 uses CPU int8, two threads, a beam of three and bounded output. Unchanged English text reuses its Arabic fields. Arabic labels distinguish automated and edited translations. The supplied snapshot has edited Arabic. To correct an item, edit its Arabic fields, set `translation` to `edited`, update the snapshot timestamp in UTC and validate. Future changes to the English copy can require another review.

A small local comparison found [Argos](https://github.com/argosopentech/argospm-index) left two sample headlines largely untranslated. The smaller [OPUS-MT ONNX model](https://huggingface.co/Xenova/opus-mt-en-ar) used about 114 MB but mangled some technical names. TC Big preserved more names and produced better phrasing on the sample. A local run from empty JSON with cached weights took about 24 seconds and yielded 16 stories, with one failed translation skipped. This was a smoke test, not a formal quality benchmark. Number checks, script detection and repetition limits cannot guarantee factual accuracy. Review sensitive terminology against the publisher link.

The brand files are unchanged transparent variants 6 and 7 from the [official shared assets](https://drive.google.com/drive/folders/1PWnb816jkjdj0UcUCWqOYLv6smMRcKpn). No web licenses for Nexa or Ara Etab AlMonie’ee were supplied, so the site serves Manrope and Cairo locally. Font licenses and library notices ship in `public/`. The WebP sheets are original AI-generated topic illustrations. They do not depict specific events. CSS falls back to a category icon. The source licenses above do not confer rights to the Support Squad logo.

## Deployment after owner approval

1. After approval, put the source at the root of a public GitHub repository on `main`. Include the hidden `.github` directory, lockfile and public data. Keep caches, model files and secrets out of Git. A public repository and standard Linux runners are the intended free path under [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) and [Pages availability](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).
2. Enable Actions and allow the workflow token to write contents on main for the news and reservation commits. Review branch protection and restrict changes to workflows and dependencies to trusted maintainers. Checks on pull requests use read permissions and no Discord secret.
3. Under **Settings → Pages**, choose **GitHub Actions**. Restrict the `github-pages` environment to main. Configure repository variables under **Settings → Secrets and variables → Actions**.
4. Set `SITE_URL` to the actual base, such as `https://OWNER.github.io/REPOSITORY`. Enable Pages and run **Refresh and publish** manually on main. Check the resulting public address and `news.json`. Enable automation for ongoing updates. Manual runs never send Discord messages. The prune-only option can still publish changed data if Pages is enabled.

| Name | Type | Default and effect |
| --- | --- | --- |
| `AUTOMATION_ENABLED` | Variable | Off. Set to `true` for hourly refreshes and relevant pushes |
| `PAGES_ENABLED` | Variable | Off. Set to `true` only after approval to publish |
| `SITE_URL` | Variable | Required for publishing. Use the HTTPS base without query or fragment |
| `DISCORD_ENABLED` | Variable | Off. Requires separate owner approval and an enabled schedule and site |
| `DIGEST_HOUR` | Variable | 18 by default. Use a whole local hour from 0 to 23 in Riyadh |
| `DISCORD_WEBHOOK_URL` | **Actions secret** | Absent. Only the final scheduled delivery step receives it |

The scheduled workflow runs at the top of every UTC hour. One concurrency group serializes refreshes, publication and delivery. A fingerprint of build inputs is compared with the deployed `revision.txt`. A 404 bootstraps deployment, equal fingerprints skip the build, and other network errors fail closed until a retry. A separate checks workflow tests source changes. Action revisions are pinned. Review the [GitHub schedule behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) and [Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits). Jobs may be delayed or dropped. Check for disabled schedules after extended inactivity.

## Discord setup after separate approval

In the intended Discord channel, create a webhook under **Integrations**. Store its standard discord.com webhook URL only as the Actions secret above. Never paste it into a file, client variable, issue, screenshot, log or chat. Rotate it immediately if disclosed. Set the enable variable only when delivery is authorized. Disable it to stop delivery.

The first successful scheduled run at or after 18:00 Asia/Riyadh (15:00 UTC) selects exactly one highest-ranked previously unseen story when any are eligible. A delayed run can catch up before local midnight. With no new stories there is no message. The branded embed contains separate English and Arabic headline/summary sections, a large category-matched image below the text, linked publisher attribution, a clickable platform title, and a branded footer with the original publication date. The source and licensing metadata remain in the article dataset. All mentions are suppressed. The [webhook](https://docs.discord.com/developers/resources/webhook) is never used by local preview or tests.

For at-most-once delivery, the workflow commits the Riyadh date and minimal active IDs in `.github/digest.json` before posting. A failed push stops delivery. A timeout or outage after reservation can miss that day’s digest. Check the channel before manually changing a reservation. There is no blind resend.

## Troubleshooting and maintenance

- **No stories** — Check the device clock, run refresh and validate, then rebuild. Empty categories remain empty when nothing passes the filters.
- **Feed skipped** — Check for redirects, malformed XML, missing original dates, changed hosts and publisher terms. Keep the existing dataset while debugging.
- **Translation skipped** — Check public model availability, disk space, numerical mismatches and CPU runtime support. Run the translation smoke test. Clear only the ignored model cache if damaged. Never bypass checksum validation.
- **Page unchanged** — Confirm the Pages URL, revision file, workflow permissions, branch name and environment rules. A cached CDN response may delay visibility. The UI hides expired items independently.
- **No digest** — Verify the three switches, scheduled trigger, secret name, Riyadh date, prior reservation and eligible headlines. Never print the webhook. Manual workflow dispatch cannot trigger delivery.
- **Maintenance** — Update direct npm versions and the lockfile together. Pin Python changes and model digests after review. Run both test suites, the model smoke test and production build. Recheck source rights periodically and before broadening coverage.
