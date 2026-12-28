"""The report in your language.

Every sentence and label the HTML report shows is looked up here by its English text, so the English report is the
source and a language is a table under it. `Lang(code)` is a callable: `L("Visibility")` gives the label, and
`L("{n} of your {total} questions", n=3, total=5)` fills a template, which keeps the same `{fields}` in every
language. Plurals go through `L.n(count, "answer")`, dates through `L.date(iso)`, a list through `L.listed(items)`.

Languages: the six the README comes in. A text that has no entry for a language falls back to English, so a
missing line is a wrong word on the page, never a crash. `python3 -m marmalade.i18n` lists what is missing.
"""
import datetime

LANGUAGES = {"en": "English", "es": "Español", "fr": "Français", "de": "Deutsch", "pt": "Português", "ja": "日本語", "zh": "中文"}

# Month names, long and short, for dates in text.
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
}
SHORT_MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "de": ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."],
    "pt": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
}
# Country and language names for the sentence that says who the questions were asked as. English comes from metrics.
COUNTRY_NAMES = {
    "es": {"US": "Estados Unidos", "GB": "el Reino Unido", "UK": "el Reino Unido", "CA": "Canadá", "AU": "Australia", "DE": "Alemania", "FR": "Francia", "ES": "España",
           "IT": "Italia", "NL": "los Países Bajos", "BR": "Brasil", "MX": "México", "AR": "Argentina", "JP": "Japón", "IN": "India", "CH": "Suiza", "BE": "Bélgica", "PT": "Portugal"},
    "fr": {"US": "les États-Unis", "GB": "le Royaume-Uni", "UK": "le Royaume-Uni", "CA": "le Canada", "AU": "l'Australie", "DE": "l'Allemagne", "FR": "la France", "ES": "l'Espagne",
           "IT": "l'Italie", "NL": "les Pays-Bas", "BR": "le Brésil", "MX": "le Mexique", "JP": "le Japon", "IN": "l'Inde", "CH": "la Suisse", "BE": "la Belgique", "PT": "le Portugal"},
    "de": {"US": "den USA", "GB": "Großbritannien", "UK": "Großbritannien", "CA": "Kanada", "AU": "Australien", "DE": "Deutschland", "FR": "Frankreich", "ES": "Spanien",
           "IT": "Italien", "NL": "den Niederlanden", "BR": "Brasilien", "MX": "Mexiko", "JP": "Japan", "IN": "Indien", "CH": "der Schweiz", "AT": "Österreich", "BE": "Belgien"},
    "pt": {"US": "os EUA", "GB": "o Reino Unido", "UK": "o Reino Unido", "CA": "o Canadá", "AU": "a Austrália", "DE": "a Alemanha", "FR": "a França", "ES": "a Espanha",
           "IT": "a Itália", "NL": "os Países Baixos", "BR": "o Brasil", "MX": "o México", "AR": "a Argentina", "JP": "o Japão", "IN": "a Índia", "PT": "Portugal"},
    "ja": {"US": "米国", "GB": "英国", "UK": "英国", "CA": "カナダ", "AU": "オーストラリア", "DE": "ドイツ", "FR": "フランス", "ES": "スペイン", "IT": "イタリア",
           "NL": "オランダ", "BR": "ブラジル", "MX": "メキシコ", "JP": "日本", "IN": "インド", "KR": "韓国", "SG": "シンガポール", "CH": "スイス"},
    "zh": {"US": "美国", "GB": "英国", "UK": "英国", "CA": "加拿大", "AU": "澳大利亚", "DE": "德国", "FR": "法国", "ES": "西班牙", "IT": "意大利",
           "NL": "荷兰", "BR": "巴西", "MX": "墨西哥", "JP": "日本", "IN": "印度", "KR": "韩国", "SG": "新加坡", "CH": "瑞士"},
}
LANGUAGE_WORDS = {
    "es": {"en": "inglés", "fr": "francés", "de": "alemán", "es": "español", "it": "italiano", "nl": "neerlandés", "pt": "portugués", "ja": "japonés", "ko": "coreano", "zh": "chino"},
    "fr": {"en": "anglais", "fr": "français", "de": "allemand", "es": "espagnol", "it": "italien", "nl": "néerlandais", "pt": "portugais", "ja": "japonais", "ko": "coréen", "zh": "chinois"},
    "de": {"en": "Englisch", "fr": "Französisch", "de": "Deutsch", "es": "Spanisch", "it": "Italienisch", "nl": "Niederländisch", "pt": "Portugiesisch", "ja": "Japanisch", "ko": "Koreanisch", "zh": "Chinesisch"},
    "pt": {"en": "inglês", "fr": "francês", "de": "alemão", "es": "espanhol", "it": "italiano", "nl": "neerlandês", "pt": "português", "ja": "japonês", "ko": "coreano", "zh": "chinês"},
    "ja": {"en": "英語", "fr": "フランス語", "de": "ドイツ語", "es": "スペイン語", "it": "イタリア語", "nl": "オランダ語", "pt": "ポルトガル語", "ja": "日本語", "ko": "韓国語", "zh": "中国語"},
    "zh": {"en": "英语", "fr": "法语", "de": "德语", "es": "西班牙语", "it": "意大利语", "nl": "荷兰语", "pt": "葡萄牙语", "ja": "日语", "ko": "韩语", "zh": "中文"},
}
STRINGS = {}        # English text -> {language: text}; filled from marmalade/languages/<code>.py below


def code(lang):
    """'pt-BR' -> 'pt', 'zh_CN' -> 'zh', anything unknown -> 'en'."""
    short = str(lang or "en").replace("_", "-").split("-")[0].lower()
    return short if short in LANGUAGES else "en"


class Lang:
    """The language a report is written in. Call it with English text to get that text in this language."""

    def __init__(self, lang="en"):
        self.code = code(lang)

    def __call__(self, text, **fields):
        out = STRINGS.get(text, {}).get(self.code, text) if self.code != "en" else text
        return out.format(**fields) if fields else out

    @property
    def sp(self):
        """What goes between two sentences: a space, or nothing in Japanese and Chinese."""
        return "" if self.code in ("ja", "zh") else " "

    def n(self, count, word):
        """A count with its noun: `L.n(3, "answer")` -> "3 answers", in this language's plural."""
        one = count == 1 or (self.code == "fr" and count in (0, 1))
        return self(f"{{n}} {word}" if one else f"{{n}} {word}s", n=f"{count:,}")

    def one(self, count, single, several, **fields):
        """One of two templates by count: the singular for 1 (and 0 in French), the other otherwise."""
        return self(single if count == 1 or (self.code == "fr" and count in (0, 1)) else several, **fields)

    def date(self, iso):
        """2026-11-20 -> "20 November 2026", in this language's own order."""
        d = datetime.date.fromisoformat(iso)
        if self.code in ("ja", "zh"):
            return f"{d.year}年{d.month}月{d.day}日"
        month = MONTHS[self.code][d.month - 1]
        if self.code == "de":
            return f"{d.day}. {month} {d.year}"
        if self.code in ("es", "pt"):
            return f"{d.day} de {month} de {d.year}"
        return f"{d.day} {month} {d.year}"

    def date_no_year(self, iso):
        """The date without its year, for the first half of a range inside one year: "3 May", "3 de mayo", "3. Mai"."""
        d = datetime.date.fromisoformat(iso)
        if self.code in ("ja", "zh"):
            return f"{d.month}月{d.day}日"
        month = MONTHS[self.code][d.month - 1]
        return {"de": f"{d.day}. {month}", "es": f"{d.day} de {month}", "pt": f"{d.day} de {month}"}.get(self.code, f"{d.day} {month}")

    def month(self, iso):
        """2026-12-27 -> "December 2026", for something dated to its month."""
        d = datetime.date.fromisoformat(iso)
        if self.code in ("ja", "zh"):
            return f"{d.year}年{d.month}月"
        month = MONTHS[self.code][d.month - 1]
        return f"{month} de {d.year}" if self.code in ("es", "pt") else f"{month} {d.year}"

    def day(self, iso):
        """2026-10-31 -> "31 Oct", for an axis inside one report period."""
        d = datetime.date.fromisoformat(iso)
        if self.code in ("ja", "zh"):
            return f"{d.month}月{d.day}日"
        return f"{d.day}{'.' if self.code == 'de' else ''} {SHORT_MONTHS[self.code][d.month - 1]}"

    def ordinal(self, n):
        if self.code == "en":
            return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
        return {"es": f"{n}.º", "pt": f"{n}.º", "fr": "1er" if n == 1 else f"{n}e", "de": f"{n}.", "ja": f"{n}位", "zh": f"第{n}"}[self.code]

    def share(self, v):
        """A share for a sentence: "under 1%" rather than a 0% that is not zero."""
        return self("under 1%") if 0 < v < 0.005 else ("-" if v is None else f"{v * 100:.0f}%")

    def listed(self, items):
        """["a", "b", "c"] -> "a, b, c": items in a row, with "、" between them in Japanese and Chinese."""
        return ("、" if self.code in ("ja", "zh") else ", ").join(items)

    def parts(self, parts):
        """The parts of one sentence, each of which may hold a list, with a semicolon between them as this language
        writes one: "; ", " ; " in French, "；" in Japanese and Chinese."""
        return {"fr": " ; ", "ja": "；", "zh": "；"}.get(self.code, "; ").join(parts)

    def percent(self, n):
        """98 -> "98%", or "98 %" in German and French, which put a space before the sign."""
        return f"{n} %" if self.code in ("de", "fr") else f"{n}%"

    def names(self, names, cap=3):
        """["A"] -> A, ["A", "B"] -> A and B, more -> A, B and 2 others."""
        if len(names) > cap:
            names = names[:cap - 1] + [self("{n} others", n=len(names) - cap + 1)]
        return names[0] if len(names) == 1 else self("{list} and {last}", list=", ".join(names[:-1]), last=names[-1])

    def either(self, terms):
        """["Shopify"] -> Shopify, ["Palantir Foundry", "Foundry"] -> Palantir Foundry or Foundry."""
        return terms[0] if len(terms) == 1 else self("{list} or {last}", list=", ".join(terms[:-1]), last=terms[-1])

    def country(self, code):
        """DE -> Germany, as it reads after "in" in this language. The code itself when the name is not known."""
        from . import metrics
        c = code.upper()
        return (COUNTRY_NAMES.get(self.code, {}).get(c) if self.code != "en" else None) or metrics.COUNTRIES.get(c, c)

    def language(self, code):
        """de -> German, in this language. The code itself when the name is not known."""
        from . import metrics
        l_ = code.lower()
        return (LANGUAGE_WORDS.get(self.code, {}).get(l_) if self.code != "en" else None) or metrics.LANGUAGE_NAMES.get(l_, code)

    def market(self, country, language):
        """US, en -> "a buyer in the US, in English"."""
        from . import metrics
        if self.code == "en":
            return metrics.market(country, language)
        return self("a buyer in {country}, in {language}", country=self.country(country), language=self.language(language))


EN = Lang("en")


def used():
    """Every English text the code looks up: the literal first argument of each `L(...)`, or a module constant named
    there, and both forms of each `L.n(count, "word")` -> {text: file}. Read from the source, so a new label with no
    entry in any table is caught too."""
    import ast
    from pathlib import Path
    out = {}
    for p in sorted(Path(__file__).parent.rglob("*.py")):
        if "languages" in p.parts:
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        consts = {t.id: n.value.value for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                  and isinstance(n.value.value, str) for t in n.targets if isinstance(t, ast.Name)}
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call) or not n.args:
                continue
            plural = isinstance(n.func, ast.Attribute) and n.func.attr == "n" and isinstance(n.func.value, ast.Name) and n.func.value.id == "L"
            if not plural and not (isinstance(n.func, ast.Name) and n.func.id == "L"):
                continue
            a = n.args[1] if plural and len(n.args) > 1 else None if plural else n.args[0]
            text = a.value if isinstance(a, ast.Constant) and isinstance(a.value, str) else consts.get(a.id) if isinstance(a, ast.Name) else None
            if text is None:
                continue
            for t in ([f"{{n}} {text}", f"{{n}} {text}s"] if plural else [text]):
                out.setdefault(t, p.name)
    return out


def missing(lang=None):
    """Which English texts have no entry for a language -> {language: [text, ...]}: those in another language's table,
    and those the code looks up that no table has."""
    langs = [lang] if lang else [k for k in LANGUAGES if k != "en"]
    texts = list(STRINGS) + [t for t in used() if t not in STRINGS]
    return {k: [t for t in texts if k not in STRINGS.get(t, {})] for k in langs}


def _add(lang, table):
    for text, value in table.items():
        STRINGS.setdefault(text, {})[lang] = value


def _load():
    """Read every language module into STRINGS once."""
    import importlib
    for k in LANGUAGES:
        if k == "en":
            continue
        try:
            table = importlib.import_module(f".languages.{k}", __package__).TABLE
        except ImportError:
            continue
        _add(k, table)


_load()


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")    # a console that cannot show a language's own name prints "?" in its place
    gaps = missing()
    for k, v in gaps.items():
        print(f"{LANGUAGES[k]}: {len(v)} missing" + (": " + "; ".join(v[:5]) if v else ""))
    sys.exit(1 if any(gaps.values()) else 0)
