# Decaf Sans

A user-interface sans that looks and measures like Segoe UI, without the restricted ingredient.

![Decaf Sans specimen](docs/specimen.png)

Segoe UI is licensed with Windows and can't be bundled with other software. [Selawik](https://github.com/microsoft/Selawik), Microsoft's open replacement, matches its letter widths but not its shapes. Decaf Sans keeps the widths and replaces most of the shapes, using glyphs from sixteen open-licensed fonts, resized and reweighted to sit together.

- **Same widths as Selawik**, for every glyph, so layouts built around Segoe UI don't move.
- **Full-height lowercase.** Selawik's is about 5% shorter than it declares.
- **No hinting**, so renderers that force hinting have nothing to distort.
- **Open.** SIL Open Font License 1.1.

## Status

Version 0.12, regular weight only. Known gaps:

- No bold, italic or other weights
- No kerning work yet
- Accented letters don't all share the redrawn base shapes
- Not yet reviewed at 12px in a real application

## Use

Take `fonts/DecafSans-Regular.ttf`. The family name is `Decaf Sans`.

In [GPUI](https://github.com/zed-industries/gpui):

```rust
use std::borrow::Cow;

cx.text_system().add_fonts(vec![Cow::Borrowed(
    include_bytes!("../assets/DecafSans-Regular.ttf").as_slice(),
)])?;
```

Then set `.font_family("Decaf Sans")` on the root element.

On the web:

```css
@font-face {
  font-family: "Decaf Sans";
  src: url("DecafSans-Regular.ttf") format("truetype");
}
body { font-family: "Segoe UI", "Decaf Sans", sans-serif; }
```

## Build

The font is built from Selawik and its fifteen donor fonts by following [recipe.toml](recipe.toml), which records every scale, weight change, moved point and drawn shape. Python 3.11 or later:

```sh
pip install -r requirements.txt
python tools/fetch.py    # download the source fonts, pinned by hash
python tools/build.py    # write fonts/DecafSans-Regular.ttf
```

Segoe UI is not needed. `python tools/build.py --check` confirms that the committed font matches the recipe. Edit the recipe, not the font.

To compare with a font you already have:

```sh
python tools/compare.py path/to/reference.ttf
```

Don't commit proprietary fonts to this repository.

## How close is it, and how was it made?

No outline data from Segoe UI is included. Donor glyphs were scaled to proportions measured from Segoe UI, and their weight was tuned against it. Some simple shapes were redrawn by hand at positions measured from it, among them `1`, `2`, `j`, `?`, the tail of `Q`, the leg of `R` and much of the punctuation. A few of those come out nearly identical. [docs/GLYPHS.md](docs/GLYPHS.md) lists them, and the recipe has the exact numbers.

## License

[SIL Open Font License 1.1](OFL.txt). Copyright 2026 Public Works Projects and contributors, with the copyright notices of all sixteen source fonts included. Keep `OFL.txt` with the font when you redistribute it.

Segoe and Selawik are trademarks of Microsoft Corporation. Decaf Sans is not affiliated with or endorsed by Microsoft or the authors of the source fonts.
