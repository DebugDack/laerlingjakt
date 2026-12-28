# Lærlingjakt – project brief

Paste this into the Claude Project instructions. It is also kept in the repo at `kilde/PROSJEKT.md`.

## What it is
Lærlingjakt is a Norwegian web app (PWA) that helps students find and apply for an apprenticeship (læreplass), in every trade, across all of Norway. It started for a friend who wanted electrician apprenticeships in Oslo. There is also a company dashboard where companies can see applicants and statistics. The owner is James; his GitHub user is DebugDack.

## Where things are
- **Live site:** https://laerlingjakt.no. The custom domain is set on GitHub Pages; the old address https://debugdack.github.io/laerlingjakt/ redirects there.
- **Repo:** github.com/DebugDack/laerlingjakt, branch main, served from the root.
  - The root holds the BUILT site: index.html, bedrift.html, sw.js, manifest, icons, and data/f01–f56.json (one file per county).
  - The `kilde/` folder holds the SOURCE: the app template, build and test scripts, schema.sql and sb.js.
- **Domain:** bought at Domeneshop (portal.domene.shop → DNS Manager).
  - GitHub Pages: 4 A records (185.199.108–111.153) and www CNAME → debugdack.github.io.
  - Resend: resend._domainkey TXT, plus CNAMEs rsend and send.
- **Supabase:** project «laerlingjakt», ref vkigwbkepjivuscebcgt, region Stockholm, Free plan.
  - URL https://vkigwbkepjivuscebcgt.supabase.co
  - Publishable key sb_publishable_tOrKEcuLerjIkV2rRiikRg_f3yPUOmD. This key is public. Never use or ask for the secret key.
  - Schema: see kilde/schema.sql (also saved as a snippet in the SQL editor).
  - Tables: companies (20,643 rows), student_profiles, applications, company_members, company_profiles, events.
  - RPCs: claim_company, my_companies, set_application_status, set_outcome, company_stats, delete_me.
  - RLS is on for all tables and was tested against the live API.
  - Anonymous sign-ins are on.
- **Resend:** the domain laerlingjakt.no is added in the Ireland region (eu-west-1). Its status was «Pending» on 28 December 2026.
- **claude.ai artifacts:**
  - James's copy with demo data: https://claude.ai/artifact/GMuyCvmXMXvErgQKN4MAhB (slug 7c649940-c577-4d2c-a8e5-192909ecd6ce).
  - Friend's copy: https://claude.ai/artifact/LFJDyFCJ6JyvFnVs1SgYzE (slug 9bdca968-7922-4530-abcc-dfa16487627b).

## How the source works
- **The template, `kilde/app.html`:**
  - The main JS is inside `<script type="text/plain" id="appjs">`. A loader fetches `data/f{fylke}.json` (from the profile's county, default 03 Oslo), sets `window.__D`, then runs the app code.
  - Placeholders: `__LOGO__` (logo.svg.txt), `__DATE__` (date.txt), `__DEMO__` (true only in James's artifact), and `<!--PWA-->`.
- **`build.py`** builds web/index.html (for GitHub, with PWA tags), art_james/ (with demo data) and art_friend/, and copies bedrift.html. The paths inside are absolute (/home/claude/...), so adjust them if the folders change.
- **`build_nat.py`** builds the per-county data files from NLR (nlr.udir.no) and Brreg data. The raw input files are not in the repo; the built data/*.json is.
- **Tests:**
  - `test_app.py` drives the student app through the artifact emulator with Playwright: 437 checks, all passing.
  - `test_bedrift.py` tests the company dashboard with plain Playwright, using file://.
- **Deploying:**
  - GitHub: upload the built files at github.com/DebugDack/laerlingjakt/upload/main using James's Chrome. When sw.js changes, bump its cache name; the current one is `laerlingjakt-v12`.
  - Artifacts: publish_files to both slugs.
- **localStorage:** keys start with `lpe_` for the student app and `lpb_` for the dashboard demo. Supabase sessions are stored under `lj_sb` (student) and `lj_sbb` (company).

## Design rules (from James)
- Clean Norwegian style, like FINN: calm, uncluttered and professional. It must never look «made by AI».
- Works on both phone and PC, with light and dark mode.
- Font: Schibsted Grotesk. Colours: green #135c3e, accent #b7df74.
- Logo: a white «æ» on a green rounded square with a light-green dot. Never a builder's hat.
- All text is in Norwegian (bokmål).
- Students must never feel like they are logging in: they get invisible anonymous accounts, and an email code only when actually needed. No passwords.

## Working with James
- Be concise and direct, and don't dump too much at once.
- Test properly before saying something works.
- Every time you deliver an update, include ALL the links: the live site (GitHub) and both artifacts.
- James posts and pays for things himself. Never type passwords or API keys. He pastes keys himself, for example the Resend key into the Supabase SMTP settings.

## Status (28 December 2026)
Done:
- Student app covering all of Norway: matching, lists, company pages, AI or template cover letters, PDFs, bulk send via Gmail in the artifact, a tracker, settings, and a welcome screen.
- Company dashboard (bedrift.html) with demo data: overview with KPIs, chart and funnel, applicants with status, search, CSV export and reply templates, profile editing, and a plan tab.
- Supabase backend: schema, auth settings and the company register are all in place.
- Domain bought and DNS set up.

Done since then (28 December 2026, evening):
- Resend is verified. Supabase SMTP goes through Resend (noreply@laerlingjakt.no), and the code emails are in Norwegian, with {{ .Token }} in the subject and body. Site URL is https://laerlingjakt.no.
- GitHub Pages: the custom domain's DNS check passed and the certificate is being issued. Enforce HTTPS is still to be turned on.
- The database connection is built and live:
  - sb.js (LJCloud), which only runs on laerlingjakt.no and debugdack.github.io, never in artifacts.
  - Student app: «sendt» → applications; views and contacts → events; ja/nei → set_outcome; the «Tar inn lærlinger nå» badge; «Slett alle data» → delete_me.
  - bedrift.html: real OTP login, claim_company, and real data (applications, company_stats, company_profiles upsert, set_application_status), with the demo still available.
  - personvern.html.
- my_companies now also returns fylke (schema v2 in schema.sql).

Next:
1. Turn on Enforce HTTPS in GitHub Pages once the certificate is ready.
2. Test the real company login end to end on laerlingjakt.no with James's email.
3. Add a contact email to personvern.html once James has decided on one (it currently only names James Rivera).
4. **After that:** pitch to companies and opplæringskontor in January, TikTok marketing, a private stats page, and Pluss payments (149 kr per season, or 59 kr/mnd with 1 free AI letter a week). The Vigo deadline is 1 March, so January–February is the peak.

Note: the old debugdack.github.io address has a different origin, so profiles saved in the browser there do not carry over to laerlingjakt.no.

## Agents (set up 28 December 2026)
Scheduled tasks on claude.ai. All of them write their results to the private **Agent HQ** page, https://claude.ai/artifact/GSQx82RNAMcohssFf6qmkD (slug 7d056f20-43df-46b4-a77a-4de9d474810a), using `kilde/agenter/logg.py`. The board template is `kilde/agenter/tavle.html`.
- Bug check: every night at 03:17. Runs `python3 kilde/sjekk.py` (106 checks against a local server) and checks that laerlingjakt.no is up.
- TikTok package: every morning at 07:41. The video content is in Norwegian; the notes are in English.
- Weekly report: Mondays at 08:37.
- Company leads: Mondays at 09:23. 10 companies with a Norwegian email draft. It never sends anything.
- Data check: Sundays at 20:11. Compares NLR with data/*.json.
The agents write in English for James. The app itself stays in Norwegian.
