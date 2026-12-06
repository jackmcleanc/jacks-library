"""Rule data for classifying tag hubs into IDEA / PERSON / SOURCE.
Heuristics live here; hand-curated decisions live in hub_overrides.json (name -> class)."""
import re

BOM_BOOKS = ["1 nephi","2 nephi","3 nephi","4 nephi","jacob","enos","jarom","omni","words of mormon",
             "mosiah","alma","helaman","mormon","ether","moroni"]
BIBLE_BOOKS = ["genesis","exodus","leviticus","numbers","deuteronomy","joshua","judges","ruth",
    "1 samuel","2 samuel","1 kings","2 kings","1 chronicles","2 chronicles","ezra","nehemiah","esther",
    "job","psalms","proverbs","ecclesiastes","song of solomon","isaiah","jeremiah","lamentations",
    "ezekiel","daniel","hosea","joel","amos","obadiah","jonah","micah","nahum","habakkuk","zephaniah",
    "haggai","zechariah","malachi","matthew","mark","luke","john","acts","romans","1 corinthians",
    "2 corinthians","galatians","ephesians","philippians","colossians","1 thessalonians",
    "2 thessalonians","1 timothy","2 timothy","titus","philemon","hebrews","james","1 peter",
    "2 peter","1 john","2 john","3 john","jude","revelation"]
OTHER_SCRIPTURE = ["dc","doctrine and covenants","book of mormon","the book of mormon","bible","scriptures",
    "joseph smith - history","joseph smith - matthew","the book of moses","the book of abraham",
    "articles of faith","the articles of faith","official declarations","pearl of great price",
    "jst luke","jst revelation","old testament","new testament","gospel library"]
# names that look like scripture books but are normally an idea/person in this vault (decided by data below)
AMBIGUOUS_SCRIPTURE = {"revelation","job","mark","john","james","jacob","mormon","moroni","enos","ruth","ezra","daniel",
    "joshua","jonah","acts","numbers","judges","amos"}

# provenance / organisational tags: where a note came from or how it was filed, not what it is about
SOURCE_NAME_PATTERNS = [
    r"^chapter( \d+| [a-z]+)?\b", r"^lesson\b", r"^safeguard \d", r"^enrichment [a-z]$", r"^come follow me",
    r"^how the bible came to be", r"^zc[a-z]{2,3}$",
    r"handbook", r"^church policies and guidelines$", r"^suggested study schedule$", r"^appendix$",
    r"^(?:top )?favou?rite hymns", r"^hymns$", r"^stories behind hymns$", r"^good talks$", r"^general conference$",
    r"^podcasts$", r"^books$", r"^living in the same cage$", r"^fb post$", r"^reading list$",
    r"^weekly$", r"^journal$", r"^favourites$", r"^later$", r"^interesting$", r"^funny$", r"^quotes$",
    r"^other good quotes$", r"^classics$", r"^my stuff$", r"^dc stuff$", r"^memorise$", r"^questions$",
    r"^i have a question$", r"^get started$", r"^getting started$", r"^introduction$", r"^introductory overview$",
    r"^(?:[123] )?[a-z]+(?: [a-z]+)? \d+ \d+ [a-z]", r"\bd c \d+ \d+$", r"^articles of faith \d", r"^other stories$", r"^stories of people$", r"^success stories$", r"^enrichment", r"^news from antiquity$",
]
SOURCE_RE = [re.compile(p) for p in SOURCE_NAME_PATTERNS]

# Add lowercase Source: prefixes for workplace briefing series, if you have them.
WORKPLACE_SOURCE_PREFIXES = ()

SOURCE_PREFIX_WORDS = ("book","general conference","ensign","liahona","new era","hymn","hymns","church history",
    "preach my gospel","general handbook","handbook","byu","dwarkesh") + WORKPLACE_SOURCE_PREFIXES
