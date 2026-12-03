# Elvan Sans

Elvan Sans is a modern, versatile typeface designed for seamless typography and excellent readability across digital platforms. It provides extensive support for both English (Latin) and Tamil scripts.

## History and Motivation
Elvan Sans was created by Elvan Parthasarathy as a derivative work to solve Tamil rendering and shaping issues found in existing open-source fonts. It seamlessly integrates the highly legible Tamil character set from **Mukta Malar** with the clean, geometric Latin design of **Google Sans**, producing a unified, professional typeface where both scripts match perfectly in weight and style.

## Styles
The Elvan Sans family includes 16 styles:
* Regular, Italic
* Medium, Medium Italic
* SemiBold, SemiBold Italic
* Bold, Bold Italic
(Along with 17pt optical size variants for each)

## Fit on phones
* Line height and outer limits equal those of Navil Sans, so Android text boxes are not padded or cut by unused glyphs.
* English is narrowed to 93% of Google Sans, with its stroke weight kept.
* Tamil is scaled to sit beside the English; ஐ, ஜ, ஸ்ரீ and the dandas are drawn from Navil Sans.
* Multi-script release (7,608 glyphs covering Latin, Tamil, Devanagari, Greek, Cyrillic, symbols, and companion scripts) with Navil-fitted English & Tamil proportions.

The files are static weights, not a variable font.

## Building
Run `python source/match_navil.py` from the project root. It needs `fonttools` and `uharfbuzz` and writes `fonts/ttf/`.

## License
Elvan Sans is licensed under the SIL Open Font License v1.1 (http://scripts.sil.org/OFL).
See `OFL.txt` for details.
