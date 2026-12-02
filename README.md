# Scholarship Scout

Free scholarship finder for U.S. high school seniors: https://scholarshipscout.github.io

- `index.html` is the website.
- `scholarships.json` is the scholarship list, updated weekly.
- `<state>/index.html` are the 51 state landing pages (all 50 states + DC). They are generated:
  run `python3 tools/build_state_pages.py` after every change to `scholarships.json`. It also rewrites `sitemap.xml`.
- Links to the finder can carry filters, e.g. `/?state=OH&essay=n&only=soon#list`
  (params: state, q, cat, essay, min, show, sort, only, month).
