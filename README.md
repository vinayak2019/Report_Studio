# Report Studio
A structured, classroom-oriented writing environment for instructors and students, built with Streamlit and a self-contained JavaScript rich-text component.

## Quick start (local demonstration)
Python 3.11–3.12 recommended. Run from this directory:

```bash
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and replace its contents with:

```toml
LOCAL_DEMO = true
INSTRUCTOR_PASSWORD = "choose-a-local-demo-password"
PUBLIC_BASE_URL = "http://localhost:8501"
```

Run `streamlit run app.py`. Local mode creates a SQLite file on disk. Do not use local mode for real submissions in Community Cloud. Never commit the secrets file, database or student reports.

## Deploy on Streamlit Community Cloud
1. Extract the ZIP. Create a **private** GitHub repository and upload the contents of this directory, including the hidden `.streamlit/config.toml` directory/file. Do not upload your real secrets.
2. Create a persistent PostgreSQL database (use an institution-approved provider; e.g. a managed PostgreSQL instance). Keep its connection string private. Choose a database user with permission to create the two application tables.
3. Sign in at https://share.streamlit.io, create an app from the GitHub repository, choose its branch and set the entrypoint to `app.py`. Select Python 3.12 if prompted. Choose the intended public app subdomain.
4. In **Advanced settings → Secrets**, enter:

```toml
INSTRUCTOR_PASSWORD = "PASTE A LONG RANDOM PASSWORD AT LEAST 16 CHARACTERS"
DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@HOST:5432/DB?sslmode=require"
PUBLIC_BASE_URL = "https://your-chosen-subdomain.streamlit.app"
```

Use the exact connection string provided by your database service, with any required URL-encoding; use a connection endpoint compatible with psycopg and your hosting network. Do not set LOCAL_DEMO in public hosting. Set the exact public base URL before accepting submissions; it is embedded in QR codes and PDF links.
5. Deploy and configure the app's sharing settings so students can access it without having to sign into Streamlit. Verify the public URL in a private browser window.
6. Run the pilot checklist below with fictional data. Only after your college approves handling student data on the selected hosting and database services, use it with real student reports.

Official deployment guide: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
Secrets guide: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management

## Instructor workflow
- Choose **Instructor**, enter the configured password.
- Create an assignment: course, report title, optional general instructions and one scaffold section per line in the form `Title | guiding prompt`. All sections must be completed. The default scaffold is a five-section lab report.
- Share the generated assignment access code (not the instructor password).
- Inspect draft and submission status, elapsed/observed time, visibility events, blocked clipboard actions, and individual event timestamps. Export the CSV summary, event JSON, and submitted original PDF.
- Close the assignment to prevent new reports/final submissions, or reopen it. Existing drafts remain savable.
- For a different scaffold, create a new assignment. Existing assignments' scaffolds are intentionally not editable in this MVP.

## Student workflow
- Enter name and assignment code; acknowledge the activity-recording notice.
- Save the private resume code. It is the access credential for both drafts and submissions; it cannot be recovered by the instructor using the current UI.
- Write directly in the section editors. Formatting supports bold, italics, underline, superscripts, subscripts, paragraph headings, bulleted and numbered lists, undo/redo.
- Clipboard cut/copy/paste and drag/drop actions are blocked inside the editor and attempts are logged. The browser's general copy functions are not disabled elsewhere (e.g. the resume code).
- Autosaving runs after edits, with periodic heartbeats and additional event saves. Before leaving, click Save draft and wait for “Saved just now”. Use one editor tab at a time. Resume from the home screen using the private code.
- Submit only when all sections are complete. Once confirmed, the text is locked and the original PDF is stored. The PDF has report ID, submission timestamp (UTC), elapsed time, and a QR footer on each page pointing to a verification page. That page downloads the exact stored original PDF and shows its SHA-256 fingerprint.

## Interpreting activity records
- **Total elapsed:** Server time between creation and final submission (or last save for drafts); includes breaks and days away.
- **Page visible / tab hidden:** Approximate accumulated browser-observed intervals, reported by the editor. Hidden events include changing tabs, minimizing, and potentially locking a device. Visible does **not** mean a student was typing or paying attention.
- **Unobserved:** Elapsed time not covered by the saved intervals (offline/closed page, gaps, etc.). The sums are bounded by elapsed time and concurrent windows are not supported.
- **Focus lost/returned:** Editor-window focus, not a definitive browser tab switch. Toolbar/other controls can cause focus changes.
- **Blocked actions:** Ordinary browser copy, cut, paste and drag/drop in the editor. No contents of another tab, clipboard, camera, screen, browsing history, or individual keystroke logs are collected.
- These are best-effort signals, not misconduct detection. Browser throttling, a disconnected network, a closed tab, mobile OS behavior, accessibility tools or modified JavaScript can affect the record. No app in a normal web browser can guarantee that students cannot circumvent such controls or use another device. Do not grade on event counts alone.
- The browser timestamps are client reported; event receipt timestamp and submission time are server assigned. A QR proves which stored file the link retrieves, not identity/authorship. Student names are self-reported.

## Data & privacy
Public access means the app entry page is public, **not** that a directory of submissions is public. Instructor pages require the configured password; drafts have randomly generated private resume codes. Verification uses an unguessable bearer URL — anyone possessing the QR/link can retrieve the corresponding named PDF, so avoid posting or circulating it publicly. Only approve this sharing model after reviewing your institution's student-records policies; if needed, add institution-authenticated verification before deployment. No real student data is included in this package.
Use a strong instructor password and rotate if disclosed. For a larger deployment, add institution SSO/roster identity, instructor-specific accounts, rate limits, audit administration, retention/deletion controls and backups. Keep encrypted transport and restricted database access. Back up PostgreSQL; losing the DB loses the original PDFs and QR targets. No deletion UI is included yet; administrators must handle retention in the approved database with care.

## Pilot checklist
1. Create an assignment with fictional name and content, start a report, retain the resume code.
2. Format text and try each blocked clipboard action; verify the notice. Switch tabs and return; review the instructor's activity log.
3. Wait for a save, leave and resume. Check the formatting is retained.
4. Complete and submit. Download the original PDF, scan a footer QR and download the identical file on the verification page.
5. Confirm that resuming a submitted report cannot edit it, an incorrect token reveals nothing, and assignment closing blocks new reports/final submission.
6. For public deployment, restart/redeploy app and check the same verification link and saved drafts remain available in PostgreSQL.

## Developer notes
- `app.py`: Streamlit UI; `storage.py`: database and server-side validation; `editor/index.html`: no-CDN rich text editor and browser activity monitoring; `pdf_export.py`: ReportLab PDF export; `test_core.py`: storage and final PDF test.
- Run `python -m unittest test_core test_media -v`.
- The included DejaVu font family allows many scientific symbols in PDFs (see included license). Molecular structure drawing, equation rendering, rubric grading, and Word exports are not implemented. Rich text is sanitized before saving; PDF captures supported formatting.

## Figures and tables (v2)
- Each section has **+ Figure** and **+ Table**. Select a PNG or JPEG from your device using the file picker; clipboard paste and drag/drop remain blocked and logged. Images are resized to at most 1500 px in the browser and compressed as needed (a source file may be up to 10 MB; saved image up to 750 KB). Do not use sensitive or identifiable images without permission.
- Choose table dimensions (data rows and columns) and click **+ Table**. The first row is a header. Type directly in each cell, including subscripts and units. Click a table cell and use **+ Row**, **+ Column**, **− Row**, or **− Column**. Select a figure/table and use **Remove media** to delete it.
- Type each caption in the dashed caption field. Figures and tables are independently numbered in report order; figures have captions below and tables above. Captions are required at submission (500 characters maximum).
- A report supports up to 10 figures and 20 tables; tables have up to 40 rows including the header and 8 columns. Keep cells under 1,000 characters. The report HTML has a 12 MB limit.
- Media, captions, and data are stored with each draft in its existing database content column. No schema migration is needed. Existing saved submissions remain unchanged. The original PDF embeds figures, table grids and captions; table headers repeat across pages. Instructor preview also includes media.
- To update your deployment, replace the repository app files with the new contents (including media.py, editor/index.html, storage.py, pdf_export.py, requirements.txt and app.py). Preserve Streamlit Secrets and the existing Neon database configuration.
- Configuration diagnostics now distinguish invalid or missing settings without revealing their values.
