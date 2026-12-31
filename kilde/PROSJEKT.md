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
- **`build.py`** (`python3 kilde/build.py [out dir]`) writes index.html and the copied files to the repo root, and art_james/ (demo data) and art_friend/ to the out dir.
- **`build_nat.py`** builds the per-county data files from NLR (nlr.udir.no) and Brreg data. The raw input files are not in the repo; the built data/*.json is.
- **CV reading:** `kilde/pdfjs/` is Mozilla's PDF.js 4.10.38 (legacy build, unchanged from npm), served from our own site and loaded only when a pupil uploads a PDF. Keep it updated.
- **Tests:**
  - `test_app.py` drives the student app: `python3 kilde/test_app.py .`. Uses the artifact emulator if installed, otherwise plain Chromium. `LJ_ITER=1|2|3` runs one of the three pupils, so they can run at the same time.
  - `sprak.py` checks that every language file has every text (instant). `test_sprak.py` walks through every screen in all seven languages on phone and PC (about 35 s; `LJ_LANG=pl` for one language).
  - `test_bedrift.py` tests the company dashboard with plain Playwright, using file://.
- **Deploying:**
  - GitHub: upload the built files at github.com/DebugDack/laerlingjakt/upload/main using James's Chrome. When sw.js changes, bump its cache name; read it in sw.js.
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
- One scheduled task, «Lærlingjakt · Agents», runs every morning at 06:47: bug check (`python3 kilde/sjekk.py`) and TikTok package daily, weekly report and company leads on Mondays, data check on Sundays.
The agents write in English for James. The app itself is in Norwegian first; see Languages.

## Simpler student app (29 December 2026)
- Four tabs: Hjem, Bedrifter, Søknader, Profil. «Alle bedrifter» is reached from Bedrifter → «Alle fag». The welcome box is gone; the front page asks county and programme.
- Class link: `https://laerlingjakt.no/?k=<county>-<Vg1 or Vg2 code>`, for example `?k=46-ELELE2`. Teachers make it under «For lærere». It never changes a trade the pupil has already chosen. `qr.js` is qrcode-generator 1.4.4 (MIT).
- «Ring tre»: three companies per working day, stored in `lpe_ring`.
- After 1 March (`late()`): no countdown to next year. It runs 2 March to 31 August, and all autumn for pupils marked «Ferdig med Vg2».
- Match percentages are no longer shown, because most companies got the same number. The score still sorts the list.

## Languages (29 December 2026)
- The student app and personvern.html can be shown in English, Polish, Ukrainian, Russian, Arabic, Dari (code `fa`) and Somali. Norwegian is the default. The pupil picks with the globe at the top or under Innstillinger; `?lang=pl` in a link also works. The choice is stored in `lpe_lang`. The company dashboard is Norwegian only.
- What the pupil sends to companies (application, PDF, CV) stays Norwegian. Phone scripts show the Norwegian text to say first, then what it means. Trade and programme names keep their official Norwegian name, with the translation beside it.
- **The Norwegian text is the key.** Files: `kilde/lang/<code>.json`, with `s` (texts), `f` (trade names) and `pv` (privacy page paragraphs in order).
- **Adding or changing a text:**
  1. In HTML: write it in Norwegian, it is translated automatically (text, placeholder, title, aria-label). In JS: wrap it, `T('Søk i {x}',{x})`, or `TN('{n} bedrift','{n} bedrifter',n)` for counts. Never glue sentence parts together.
  2. Company names, phone numbers and other Latin text put into a sentence: `iso(...)`, so Arabic and Dari read in the right order.
  3. Add the text to all seven files. Counts need every plural form of the language; `sprak.py` says what is missing.
  4. In personvern.html: put `data-t` on the element and add the paragraph at the same place in every `pv`.
  5. Run `sprak.py`, `build.py`, `test_sprak.py`, and bump the cache name in sw.js.
- CSS: use logical properties (`margin-inline-start`, `inset-inline-end`), never left/right, because Arabic and Dari are right to left.
- The translations are written by Claude and have not been read by native speakers. Polish, Ukrainian, Russian, Arabic and Dari were translated back to English with Mozilla's Firefox translation models and compared, 29 December 2026. Somali had no such check. Tigrinya was left out because the quality could not be vouched for.

## Company info for students (29 December 2026)
- What a company saves in bedrift.html (`company_profiles`) is shown in the student app: badge, places, deadline and description on the company page. A saved email or phone replaces the one from the register everywhere, so applications go to «Søknader sendes til».
- A company with «Vi tar inn lærlinger nå» on, a deadline that has not passed and a trade the pupil is looking at comes first in the default sorting. It is free and the same for all. It stops at the deadline, and for a company the pupil has already contacted. Other sortings are not affected.
- No paid plan is shown on the company page (the «Fremhevet» 490 kr box was removed 30 Dec 2026). Placement in the list is never for sale.
- `test_bedriftsinfo.py` tests this from saving in the dashboard to what the pupil sees, with an imitation of Supabase, or a local PostgREST with `LJ_PGRST` and `LJ_JWT`.

## Who sees applicants (29 December 2026)
- Straight in: the company's registered email (always, and nobody can remove it), people the company has let in, and, if no email is registered, the first person on the company's own unshared website domain. Everyone else becomes a request and sees nothing.
- The person who is confirmed first manages access under «Tilgang» in bedrift.html: let in, refuse, invite by email, remove. Nobody gets an email about it. James answers only when nobody at the company is confirmed: `select * from private.company_requests;` and `select private.approve_company('ORG-NUMBER', 'EMAIL');` in the SQL Editor.
- Database part: v3 in schema.sql. The page works without it, and then hides «Tilgang».

## Polish for phones (29 December 2026)
- `pentNavn`, `pentKontor` and `pentTlf` in app.html correct register names («Gk Norge As» → «GK Norge AS») and phone numbers when they are shown. The data files are unchanged. Never use regex lookbehind in the app: iPhones before iOS 16.4 then fail to start it.
- The trade list shows eight first when there are more than ten, then «Vis flere».
- Link preview: tags in build.py, picture `deling.png` (1200 × 630), only on the live site.
- The county file starts downloading from the script in `<head>` (`window.__DP`).

## Sharing CV and grades (31 December 2026)
- The pupil can type grades under Profil → CV og bilde. They stay on the device, like the CV.
- When a pupil writes an application, two boxes appear: «Del CV-teksten min» and «Del karakterene mine». Never ticked beforehand, one choice per company (`dcv` and `dkar` in `lpe_status`). Only the CV text is sent, not the PDF file. 11-digit numbers (fødselsnummer) are replaced with «[fjernet]».
- Unticking after sending deletes it from the database. Ticking after sending adds it.
- Database: v5 in schema.sql (`applications.cv` and `applications.grades`). **Run v5 before publishing the site.** If the columns are missing, applications are not saved and the dashboard does not load. Pupils may only update these two columns in their own applications. Who sees applicants is unchanged.
- «Slett alle data» now stops with a message if our copy could not be deleted, so the pupil can try again.
- An application also reaches the dashboard when the pupil called the company first (status «Ringt»). Before, it did not.
- `test_deling.py` tests all of this in the browser against a temporary local PostgreSQL with schema.sql.

## Pages for Google (31 December 2026)
- `build_fag.py` makes `/laereplass/<trade>/<county>/`, one page per trade, one per county and a front page, plus the whole root `sitemap.xml`. `build.py` runs it. Never edit `laereplass/` by hand. New static pages for the site map go in `kilde/sitemap.xml`.
- A trade and county page needs at least 15 approved companies (`MIN`). Trades need a natural search phrase in `SOM`; the script stops if one is missing.
- The text says "godkjent", never that there are open places. Only company name, place, apprentices (Oslo) or employees are shown, no contact details.
- The button uses `/?f=<county>-<trade code>`. A new pupil gets that county and trade. A pupil who already chose trades sees the list for the link, and nothing saved is changed (`GJEST` in app.html).
- `googlefc2e4806d63b54f0.html` in the root proves to Google Search Console that the site is ours. Never delete it.
- `test_fag.py` checks every page against the data, and the button (about 20 s).

## Visit counter (31 December 2026)
- `teller.js` (source in `kilde/`) counts a visit when someone arrives from outside. Reloads and clicks inside the site are not counted. It sends only page type and source to `count_visit`; nothing is stored on the device. Not in the artifacts.
- Database: `kilde/besok.sql` (table `private.visits`, daily totals only; `owner_visits` for `statistikk.html`).
- To mark a link: `https://laerlingjakt.no/?fra=tiktok` (also snapchat, instagram, facebook, google, skole, annonse). Class links (`?k=`) count as «Klasselenke».
- Test: `python3 kilde/test_besok.py`.
