# pyworkforce documentation

This folder contains the [VitePress](https://vitepress.dev/) documentation site
for pyworkforce, published to GitHub Pages at
<https://pyworkforce.rodrigo-arenas.com/>.

## Local development

```bash
cd docs
npm install
npm run docs:dev      # start a local dev server with hot reload
npm run docs:build    # build the static site into .vitepress/dist
npm run docs:preview  # preview the built site
```

## Documentation checks

VitePress renders inline `$...$` and display `$$...$$` with MathJax during the
build. Put display delimiters on their own lines and explain the symbols in
nearby prose. Use ordinary punctuation in prose; the build checks reject em
dashes and their HTML entity forms in sources and rendered pages.

The focused artifact tests require Python with pytest and the installed Node
dependencies. From this directory, build both modes sequentially into ignored
output folders, generate the root Pages artifact, then run the tests (PowerShell):

```powershell
$env:PYWORKFORCE_BUILD_ROOT = Join-Path (Get-Location) '.vitepress/dist'
$env:DOCS_VERSION = 'stable'
node node_modules/vitepress/bin/vitepress.js build . --outDir (Join-Path $env:PYWORKFORCE_BUILD_ROOT stable)
$env:DOCS_VERSION = 'development'
node node_modules/vitepress/bin/vitepress.js build . --outDir (Join-Path $env:PYWORKFORCE_BUILD_ROOT development)
node scripts/build-root.mjs .vitepress/dist/root
python -m pytest scripts/test_site_contract.py -q
Remove-Item Env:DOCS_VERSION, Env:PYWORKFORCE_BUILD_ROOT
```

Normal `docs:build` still produces `.vitepress/dist`; the checks do not change
the production publishing layout. `README.md` is repository guidance and is
excluded from the public documentation build.

## IndexNow

Stable deployments publish a public ownership key at `/indexnow-key.txt`.
Once the release marker is visible on the public site, CI verifies the key and
submits the changed URLs from `/stable/sitemap.xml`, including URLs removed
since the last accepted notification. Development docs and root aliases are
outside the batch. After acceptance, GitHub Actions stores the URL hashes on the
`indexnow-stable-state` branch so the state survives release tags and gaps
between deployments. The first run submits all current stable URLs.

For a local dry run after the crawl-signal builds, run
`python scripts/submit_indexnow.py --site .vitepress/dist/stable --root .vitepress/dist/root --state .vitepress/indexnow-state.json`.
If the state file is absent, the dry run includes all stable URLs. A failed
production notification leaves the previous accepted state in place so a rerun
can still notify removed URLs.

## Documentation files

- `index.md`. Landing page.
- `guide/`. Narrative guides (queuing, scheduling, rostering, shifts).
- `api/`. API reference.
- `release-notes.md`. Changelog.
- `.vitepress/config.mjs`. Site configuration and sidebar.

## Agent index

The root Pages artifact serves `/llms.txt` from `scripts/llms.txt`. Keep its links
focused on stable documentation. The artifact tests verify that every listed
URL is in the stable sitemap. This index helps tools that read it find the
main guides and API pages.

## Deployment

Pushes to `main` publish development docs and release tags publish stable
docs through `.github/workflows/docs.yml` on GitHub Pages. The stable URLs
are listed in the sitemap and development pages use `noindex,follow` so they
can be crawled for that directive. Enable Pages once in the repository settings with
**Settings → Pages → Build and deployment → Source: GitHub Actions**.
