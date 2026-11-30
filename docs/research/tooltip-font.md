# Free Friz Quadrata look-alike for tooltip images (issue #5)

Friz Quadrata (Ernst Friz, ITC/Monotype) is proprietary, so it cannot be bundled in the Docker image. Candidates below are all SIL OFL 1.1, which allows bundling and redistribution with software (OFL section 2) provided the copyright notice and OFL text ship alongside the font. The font itself may not be sold on its own (section 1). Modified versions cannot use the Reserved Font Name, so ship the files unmodified.

Sources: Google Fonts metadata and OFL.txt in https://github.com/google/fonts/tree/main/ofl, plus the upstream repos named in each METADATA.pb.

| Font | Licence | Weights | Coverage (Google subsets) | Likeness to Friz Quadrata |
|---|---|---|---|---|
| Marcellus (Astigmatic) | OFL 1.1, RFN "Marcellus" | Regular 400 only | latin, latin-ext | Closest: flared, Roman-inscription-based semi-serif with real lowercase |
| Belleza (Eduardo Tunni) | OFL 1.1 | Regular 400 only | latin, latin-ext | Good: flared humanist sans, a little lighter and more geometric |
| Cinzel (Natanael Gama) | OFL 1.1 | Variable 400-900 | latin, latin-ext | Weak for lowercase: lowercase is drawn as small caps, so item names look unlike WoW |

## Recommendation

Use Marcellus. Runner-up: Belleza.

- Marcellus has the flared Roman-capital character and a normal lowercase, which is what gives Friz Quadrata its tooltip look.
- latin-ext covers accented Latin for item names. Cyrillic, Greek and CJK are not covered by either font (fallback needed if localised names matter).
- Only one weight each. Pillow must fake bold (stroke_width) if a bold look is wanted for item titles.

## Download URLs (unmodified files, include OFL.txt)

- Marcellus: https://raw.githubusercontent.com/google/fonts/main/ofl/marcellus/Marcellus-Regular.ttf and https://raw.githubusercontent.com/google/fonts/main/ofl/marcellus/OFL.txt
- Belleza: https://raw.githubusercontent.com/google/fonts/main/ofl/belleza/Belleza-Regular.ttf and https://raw.githubusercontent.com/google/fonts/main/ofl/belleza/OFL.txt
- Specimens: https://fonts.google.com/specimen/Marcellus , https://fonts.google.com/specimen/Belleza

## Not verified

- Likeness ratings are judgement from the design descriptions, not a rendered side-by-side. Render a sample item name in both before committing.
- Glyph coverage is per Google's subset labels, not a cmap dump of the TTF. Check the specific characters needed with fontTools.
- The Friz Quadrata licence status is from general knowledge and search results; not checked against Monotype's EULA.
