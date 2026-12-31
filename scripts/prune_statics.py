import sys

from fontTools import subset
from fontTools.ttLib import TTFont


def options(flavor):
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.layout_scripts = ["*"]
    opts.name_IDs = ["*"]
    opts.name_languages = ["*"]
    opts.name_legacy = True
    opts.glyph_names = True
    opts.legacy_kern = True
    opts.notdef_glyph = True
    opts.notdef_outline = True
    opts.hinting = True
    opts.hinting_tables = ["*"]
    opts.drop_tables = []
    opts.passthrough_tables = True
    opts.prune_unicode_ranges = False
    opts.prune_codepage_ranges = False
    opts.recalc_timestamp = False
    opts.canonical_order = False
    opts.symbol_cmap = True
    opts.legacy_cmap = True
    opts.desubroutinize = False
    opts.flavor = flavor
    return opts


def prune(path):
    font = TTFont(path)
    if "fvar" in font:
        return []
    before = font.getGlyphOrder()
    sub = subset.Subsetter(options(font.flavor))
    sub.populate(unicodes=font.getBestCmap().keys())
    sub.subset(font)
    gone = sorted(set(before) - set(font.getGlyphOrder()))
    if gone:
        font.save(path)
    return gone


def main(paths):
    for path in paths:
        gone = prune(path)
        print(f"{path}: {len(gone)} unreachable glyphs removed {' '.join(gone)}".rstrip())


if __name__ == "__main__":
    main(sys.argv[1:])
