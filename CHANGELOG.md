# Changelog

Versions before 0.12 were not published.

## 0.26
- Regular: `Kc`, `Kd`, `Ke` and `Kg` are kerned less tightly, as in "Public Key".

## 0.25
- Regular: `V` and `Y` before lowercase letters are back to their 0.22 kerning. The new `p` and `q` had loosened them.
- Bold: round letters are sharper at 21px, and `g` and `@` at 12px.

## 0.24
- Bold: sharper at 9 to 29px. Horizontal strokes are now a whole number of pixels thick, as in Segoe UI Bold: one row up to 12px, two from 13px.
- New automatic test for faint rows next to those strokes.

## 0.23
- **Decaf Sans Bold**, with the widths of Selawik Bold, its own kerning and small-size hinting.
- Regular: new `p` `q` `6` `9`, with rounder counters.
- Regular: `Ş` and `ş` were a little too far left.
- The build and tests cover both fonts.

## 0.22
- Kerning: `Ta`, `Tf`, `Tx`, `Ty`, `St`, `AW` and `V` and `W` before round letters are tighter. `Tu` and `Yu` are looser, and `Co` is no longer kerned.

## 0.21
- `3`: restored a pixel row at its lower end at 12px.
- The backtick is now hinted.

## 0.20
- Added kerning for pairs that start with a capital, such as `To`, `Ty`, `Yo` and `AV`. Accented letters are included.
- New automatic test: kerned letters never touch, and lowercase, digits and punctuation are not kerned.

## 0.19
- The ends of strokes, as in `a` `s` `C`, no longer spill into the next pixel row at small sizes.
- `S`: middle stroke lowered. `&`: diagonal bent and raised.
- Fixed the crossbar of `4`, which 0.18 made fainter at small sizes. The automatic test now covers crossbars.

## 0.18
- Sharper text at 9 to 24px. Inner strokes now sit on the same pixel rows as in Segoe UI: the bar of `a` no longer disappears at 12px, and the bars of `=` and `#` are no longer too close together.
- Periods, colons and commas are full size at 11 to 15px.
- `<` and `>` are hinted.

## 0.17
- `S`: straight stroke ends, more room on the left, and the same height as the other round capitals.
- `R`: lighter where the leg meets the bowl.

## 0.16
- Added hinting for height only. Before this, capitals looked shorter than Segoe UI's at 11 to 12px, and horizontal strokes were blurry.
- The automatic test now checks heights as well as widths.

## 0.15
- Fixed text width under full hinting with FreeType 2.14. The fix in 0.13 only worked with older versions.
- Added an automatic test for it.

## 0.14
- New `K`, from Mooli. The old one was taller than the other capitals.
- `Ķ` and `Ŗ` now use the finished `K` and `R`.
- The build stops if a flat-topped capital is the wrong height.

## 0.13
- Text is no longer too wide under FreeType's full hinting (FreeType 2.13 only, see 0.15).
- 134 more characters: Selawik's Central European, Baltic and Turkish letters and a few symbols. The base is now Microsoft's complete release instead of a Latin subset.
- Accented letters now use the same base letters as unaccented ones.
- Lighter `æ œ ß þ`. Fixed the mark on `Ľ`, and the overlap in `fì`.
- The font is now built from Selawik and its donor fonts using `recipe.toml`.
- `build.py`: `shift` now works together with `splice` and `add`.
- `compare.py`: handles spaces, and can write CSV.

## 0.12
- Restored the `$` from 0.10. The 0.11 version scored closer to Segoe UI and looked worse.
- Rewrote the font's credits and license metadata.

## 0.11
- Reworked punctuation: `( ) : ; , - – — _ / \ * % $ ! " ' ~` and the backtick.

## 0.10
- New `&`. Reshaped `?` and `3`.

## 0.9
- New `y` `3` `4` `6` `7` `9`. Redrew `j` and `2`. Resized the dot on `i`.

## 0.8
- Redrew `1`, the tail of `Q` and the leg of `R`. Recut `a`.

## 0.7
- New `n` `m` `h`. Renamed to Decaf Sans.

## 0.6
- New `c` `d` `u` `b` `g` `A` `J` `@`.

## 0.5
- New `C`. Straightened the end of `G`.

## 0.4
- New `a`. Recut `e` `f` `t` so the crossbars in "ft" line up.

## 0.3
- New `r` and `s`.

## 0.2
- Thinned curves that were heavier than the stems.

## 0.1
- First version: Selawik with full-height lowercase, no hinting, and glyphs from Actor, Reddit Mono and Red Hat Mono.
