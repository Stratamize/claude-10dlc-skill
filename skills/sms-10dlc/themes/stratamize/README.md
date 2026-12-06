# Stratamize theme for build_guide.py

Builds the setup guide in the stratamize.com brand: dark stage, DM Sans, `stratamize_` wordmark, brand tokens.

    python scripts/build_guide.py business.json out/ guide/ --shots shots/ --theme themes/stratamize

`tokens.css` and `core.css` come from the Stratamize brand book; `theme.css` styles the guide with brand tokens only. The Stratamize name and rocket logo identify Stratamize: use this theme for Stratamize's own guides, and the default theme (no `--theme`) or a theme of your own for your business.

To make your own theme, copy this folder and edit `theme.json`: `css` lists the stylesheets to inline in order (relative `.woff2` font URLs are embedded so the page makes no font requests), `header` and `footer` are HTML placed around the guide, and `html_attrs` goes on the `<html>` tag.

DM Sans is copyright The DM Sans Project Authors (https://github.com/googlefonts/dm-fonts), licensed under the SIL Open Font License 1.1: https://openfontlicense.org/open-font-license-official-text/
