# Decaf Sans

A user-interface sans that looks and measures like Segoe UI, without the restricted ingredient.

![Decaf Sans specimen](docs/specimen.png)

Segoe UI is licensed with Windows and can't be bundled with other software. [Selawik](https://github.com/microsoft/Selawik), Microsoft's open replacement, matches its letter widths but not its shapes. Decaf Sans keeps the widths and replaces most of the shapes, using glyphs from 22 open-licensed fonts, resized and reweighted to sit together.

- **Same advance widths as Selawik**, for every character. Selawik's match Segoe UI's (except `ľ`), so text takes up the same horizontal space wherever the renderer uses them as they are. See [Widths in practice](#widths-in-practice).
- **Full-height lowercase.** Selawik's is about 5% shorter than it declares.
- **Hinted for height only.** At small sizes letters fill the same pixel rows as Segoe UI. Widths and vertical strokes are never adjusted.
- **348 characters**, covering Western and Central European languages and Turkish.
- **Open.** SIL Open Font License 1.1.

## Status

Version 0.24, regular and bold. Known gaps:

- No italic, semibold or light
- Segoe UI Bold also kerns some lowercase pairs and punctuation, such as `y.`. Decaf Sans Bold does not
- Kerning covers only pairs that start with a capital
- Many symbols outside ASCII, such as `©`, `®`, `«` and the fractions, are still Selawik's and look heavy
- No arrows, check mark, minus sign, `π`, `₹` or `₽`

## Use

Take `fonts/DecafSans-Regular.ttf`, and `fonts/DecafSans-Bold.ttf` if you need bold. The family name of both is `Decaf Sans`.

In [GPUI](https://github.com/zed-industries/gpui):

```rust
use std::borrow::Cow;

cx.text_system().add_fonts(vec![
    Cow::Borrowed(include_bytes!("../assets/DecafSans-Regular.ttf").as_slice()),
    Cow::Borrowed(include_bytes!("../assets/DecafSans-Bold.ttf").as_slice()),
])?;
```

Then set `.font_family("Decaf Sans")` on the root element, and `.font_weight(FontWeight::BOLD)` where you want bold.

On the web:

```css
@font-face {
  font-family: "Decaf Sans";
  src: url("DecafSans-Regular.ttf") format("truetype");
}
@font-face {
  font-family: "Decaf Sans";
  font-weight: 700;
  src: url("DecafSans-Bold.ttf") format("truetype");
}
body { font-family: "Segoe UI", "Decaf Sans", sans-serif; }
```

## Widths in practice

The advance widths stored in the font are exact, but a renderer can round them. With FreeType's full hinting, versions before 0.15 could run more than 10px wide on a 12px menu item. Since 0.15, eleven test phrases come out the same width as Segoe UI, without kerning, at every size from 10 to 16px. This was tested with FreeType 2.13.2 and 2.14.3.

Two differences remain:

- **Kerning.** Both fonts have it, but the values are not the same. With kerning on, 27 test labels are within half a pixel of Segoe UI's width at 12px, apart from one made up almost entirely of kerned pairs.
- **Line height.** It follows Segoe UI's metrics, so it is taller than Selawik's.

If a layout depends on exact widths, test it with the renderer you ship.

## Kerning

[tools/kerning.py](tools/kerning.py) works out the kerning from the gaps between Decaf Sans's own letters, so `To`, `Yo` and `AV` sit closer together. The settings are in the recipe, along with adjustments made by eye to pairs that looked different from Segoe UI. No values are copied from its kerning table. Lowercase, digits and punctuation are not kerned.

## Small sizes

[tools/hinting.py](tools/hinting.py) generates the hinting. It rounds letter heights to whole pixels, keeps horizontal strokes at least one pixel thick, and puts inner strokes such as the bar of `a` on whole rows. In the bold, up to 29px, every horizontal stroke is also a whole number of rows thick. The rows are in the recipe and were chosen to match Segoe UI, up to 32px for heights and 24px for inner strokes. It was tested at 10 to 16px in FreeType 2.13.2 and 2.14.3 and in swash 0.2.10, which GPUI uses on Linux. DirectWrite and Core Text have not been tested.

## Build

The fonts are built from Selawik and donor fonts by following [recipe.toml](recipe.toml) and [recipe-bold.toml](recipe-bold.toml), which record every scale, weight change, moved point and drawn shape. Python 3.11 or later:

```sh
pip install -r requirements.txt
python tools/fetch.py    # download the source fonts, pinned by hash
python tools/build.py    # write the fonts in fonts/
```

Segoe UI is not needed. `python tools/build.py --check` confirms that the committed fonts match the recipes. Edit the recipes, not the fonts.

To compare with a font you already have:

```sh
python tools/compare.py path/to/reference.ttf
python tools/compare.py path/to/bold-reference.ttf --style Bold
```

Don't commit proprietary fonts to this repository.

## How close is it, and how was it made?

No outline data from Segoe UI is included. Donor glyphs were scaled to proportions measured from Segoe UI, and their weight was tuned against it. Some simple shapes were redrawn by hand at positions measured from it, among them `1`, `2`, `j`, `?`, the tail of `Q`, the leg of `R` and much of the punctuation. A few of those come out nearly identical. [docs/GLYPHS.md](docs/GLYPHS.md) lists them, and the recipe has the exact numbers.

## License

[SIL Open Font License 1.1](OFL.txt). Copyright 2026 Public Works Projects and contributors, with the copyright notices of all 22 source fonts included. Keep `OFL.txt` with the font when you redistribute it.

Segoe and Selawik are trademarks of Microsoft Corporation. Decaf Sans is not affiliated with or endorsed by Microsoft or the authors of the source fonts.
