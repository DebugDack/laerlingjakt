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

Next, in this order:
1. **Wait until Resend shows «Verified»**. Then James creates a Resend API key and pastes it into Supabase → Authentication → Emails → SMTP Settings himself. Use host smtp.resend.com, port 465, user `resend`, sender noreply@laerlingjakt.no, sender name Lærlingjakt. Then write the Norwegian email templates, which must include `{{ .Token }}` for the 6-digit code. Also set Supabase → Auth → URL Configuration → Site URL to https://laerlingjakt.no.
2. **Turn on «Enforce HTTPS»** in GitHub Pages once the certificate is ready.
3. **Connect the site to the database** (this was started; sb.js is written):
   - Student app: include sb.js, then use `LJCloud('lj_sb')`.
   - When a status becomes «sendt» (setST), insert into applications with `on_conflict=student_id,org_no` and ignore-duplicates. Skip this for the demo user «Test Testesen».
   - Statuses ja/nei → rpc set_outcome (fikk/ikke).
   - Opening a company page (renderDetail) logs an events «view»; clicking phone, email or web in the detail page logs «contact». Count each once per session.
   - Show the «Tar inn lærlinger nå» badge from company_profiles (open=true).
   - «Slett alle data» → rpc delete_me.
   - Add a privacy page (personvern.html) and a note when sending: «Søknaden lagres også hos Lærlingjakt, så bedriften kan se den».
   - bedrift.html: real login (org.nr + email → /auth/v1/otp → 6-digit code → /auth/v1/verify → rpc claim_company). Then show real data: applications for that org_no, company_stats, and company_profiles upsert. Status changes go through rpc set_application_status.
   - Keep the demo as «Se et eksempel-dashbord».
   - Everything must fail quietly when there is no network or no access (in artifacts, for example).
4. **After that:** pitch to companies and opplæringskontor in January, TikTok marketing, a private stats page, and Pluss payments (149 kr per season, or 59 kr/mnd with 1 free AI letter a week). The Vigo deadline is 1 March, so January–February is the peak.

Note: the old debugdack.github.io address has a different origin, so profiles saved in the browser there do not carry over to laerlingjakt.no.
