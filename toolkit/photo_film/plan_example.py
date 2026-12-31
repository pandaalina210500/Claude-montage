"""Copy to plan.py and fill in. Keep real plans, photos and client names out of git."""
BAR = 4 * 60 / 104          # one bar of the score (music.py), seconds
END = 14 * BAR
BRAND = ('BRAND NAME', 'DESCRIPTOR'); YEAR = '2026'; TAGLINE = 'Tagline|second line'; CLOSING = 'Closing line.'
# photo key (src/<key>.jpg) -> crop: centre x, top y, height (0..1); the card is 3:4
CROP = {'photo1': (.5, .1, .7), 'photo2': (.5, .1, .7), 'photo3': (.5, .1, .7)}
NAME = {'photo1': '«Shop»'}  # caption plate; only names verified in the source
# kind, start bar, end bar, photos, [(text, style)], options. '|' = line break.
# kinds: intro hero duo trio quad fan stack textduo strip split letter capt final1 final2 outro
S = [
    ('intro', 0, 4, [], None, {}),
    ('hero', 4, 6, ['photo1'], [('Quote line|two', 'quote')], {'side': 1}),
    ('duo', 6, 8, ['photo2', 'photo3'], None, {}),
    ('final1', 8, 10, [], [('Thank you!', 'fin')], {}),
    ('outro', 10, END / BAR, [], None, {}),
]
