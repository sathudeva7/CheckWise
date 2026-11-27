# App prototype (design)

Clickable prototype of the Android app, made on 27 Nov 2026 before spec 002. It covers first run,
home, alerts, verdicts, the emergency flow, reporting, settings and "Delete my data", in English,
Sinhala and Tamil. **The Sinhala and Tamil text is a draft and needs a native speaker's review.**
Banks, links and messages are fictional.

- `Main.dc.html`, `canvas.json`: the prototype, in the format of a Claude Design canvas. To edit it,
  publish both files to a new Design canvas (`project/Main.dc.html`, `project/canvas.json`).
- `build-pdf.mjs`: renders every screen in all three languages to `docs/Suraksha-Pay-App-Prototype.pdf`.

Rebuild the PDF (macOS, from this folder):

```sh
node build-pdf.mjs Main.dc.html /tmp/walkthrough.html
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer \
  --virtual-time-budget=20000 --print-to-pdf="$PWD/../../Suraksha-Pay-App-Prototype.pdf" \
  file:///tmp/walkthrough.html
```

The app's real wording comes from `backend/app/data/templates/`; copy settled wording there, not
from this prototype.
