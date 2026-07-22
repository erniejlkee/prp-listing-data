# Publishing this folder: GitHub + Zenodo walkthrough

Goal: this folder becomes a public GitHub repo, Zenodo archives a tagged
release and issues a DOI, and the DOI goes into the paper's Data
availability statement.

## Part 1 — Put the folder on GitHub

1. Sign in at https://github.com. Click the **+** (top right) → **New
   repository**.
2. Name it `prp-listing-data` (or your preference). Set visibility
   **Public**. Do NOT check "Add a README" (we have one). Click **Create
   repository**.
3. GitHub shows setup instructions. Use the "push an existing folder"
   route. In Terminal on your Mac:

   ```bash
   cd ~/Claude/Projects/chwmeg/prp-listing-data
   git init
   git add .
   git commit -m "Data and code for Liable Without Control (RESS submission)"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/prp-listing-data.git
   git push -u origin main
   ```

   (If git asks who you are first: `git config --global user.name "Ernie
   Kee"` and `git config --global user.email erniekee@illinois.edu`.
   If the push asks for a password, GitHub requires a Personal Access
   Token instead: github.com → Settings → Developer settings → Personal
   access tokens → Generate new token (classic), scope `repo`; paste it
   as the password. Or install GitHub Desktop and use Add Local
   Repository → Publish, which handles auth for you.)

4. Refresh the repo page — you should see the README rendered.

## Part 2 — Connect Zenodo and mint the DOI

1. Go to https://zenodo.org and click **Sign up** → **Sign up with
   GitHub**. Authorize it.
2. In Zenodo: click your account menu (top right) → **GitHub** (or go to
   https://zenodo.org/account/settings/github/).
3. You'll see a list of your repositories with toggle switches. Flip ON
   the toggle next to `prp-listing-data`. (If it's not listed, click
   Sync now.)
4. Back on GitHub, create a release: repo page → **Releases** (right
   sidebar) → **Create a new release** → **Choose a tag**, type
   `v1.0.0`, click "Create new tag on publish" → title
   `v1.0.0 — RESS submission` → **Publish release**.
5. Zenodo automatically grabs the release (takes a minute or two).
   Refresh the Zenodo GitHub page — the repo now shows a DOI badge.
   Click through to the Zenodo record and copy the **Concept DOI** (the
   one that always points to the latest version — preferred for the
   paper) — it looks like `10.5281/zenodo.1234567`.
6. On the Zenodo record page, click **Edit** to polish metadata if
   needed: title, authors (Kee, Miller, Choi), description, license.
   Zenodo pre-fills much of this from CITATION.cff.

## Part 3 — Put the DOI in the paper and repo

Replace the `10.5281/zenodo.XXXXXXX` placeholder in three places:

1. `prp_manuscript.tex` — Data availability section (also replace
   YOUR-GITHUB-USERNAME in the GitHub URL)
2. `prp-listing-data/README.md`
3. `prp-listing-data/CITATION.cff` (also the repository-code URL)

Then commit/push the README + CITATION update, and recompile the
manuscript. (I can do all the placeholder substitutions — just tell me
the DOI and your GitHub username.)

## Later updates

Any time the data or code changes: commit, push, and publish a new
release (v1.0.1, …). Zenodo archives each release automatically under
the same Concept DOI, so the paper's link stays valid forever.
