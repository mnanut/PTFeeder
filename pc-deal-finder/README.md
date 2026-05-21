# pc-deal-finder

A one-shot CLI that scans Facebook Marketplace for used PCs in a given area,
filters to a target CPU + DDR5, and prints the best-priced matches.

Built for: 14th-gen Intel i7/i9 (14700/14700K/14900/14900K family) **or**
AMD 7800X3D / 7950X3D / 9800X3D / 9950X3D, with DDR5 RAM, around
Kitchener–Waterloo by default.

## Install

Requires Python 3.10+.

```bash
cd pc-deal-finder
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## Run

```bash
python -m pc_deal_finder
```

Output: a ranked Markdown table to stdout, plus `out/results.json` (raw
scrape) and `out/report.md` (formatted report).

### Flags

| Flag           | Default     | Notes                                                    |
| -------------- | ----------- | -------------------------------------------------------- |
| `--location`   | `kitchener` | FB Marketplace location slug                             |
| `--radius`     | `40`        | radius in km                                             |
| `--max-price`  | unset       | upper price filter in CAD                                |
| `--queries`    | (built-in)  | override the default search query list                   |
| `--headed`     | off         | show the browser; useful if FB shows a login wall        |
| `--no-details` | off         | skip opening each listing (faster, title-only matching)  |
| `--debug`      | off         | save a screenshot of each search page to `out/`          |

## How it works

1. For each of ~8 target queries (`gaming pc 14700`, `gaming pc 7800x3d`, …),
   opens the public Marketplace search page in headless Chromium.
2. Dismisses the "log in to continue" modal if it appears.
3. Scrolls to lazy-load more cards, extracts every `/marketplace/item/<id>`
   link with its surrounding price/title text.
4. Optionally opens each unique listing to grab the full description.
5. Runs regex classifiers over title + description to detect CPU model and
   DDR5/DDR4.
6. Keeps listings that match a target CPU **and** mention DDR5; sorts by price
   ascending (DDR4-also-mentioned listings get a small penalty as tiebreaker).

## Troubleshooting

- **All searches return 0 cards.** FB may be blocking the headless browser
  or showing a hard login wall. Rerun with `--headed --debug`, click past the
  modal once, then let it continue.
- **Wrong location.** The slug in the URL (`facebook.com/marketplace/<slug>/…`)
  varies. Try `kitchener`, `waterlooon`, or `cambridgeon`.
- **Too few matches.** Sellers often spell CPUs creatively. Add custom
  queries with `--queries "gaming computer ryzen 7800x3d" "rtx pc 14700kf"`.

## Notes

- Personal-use tool. Don't run on a schedule against FB.
- The session is anonymous — no FB account is touched.
