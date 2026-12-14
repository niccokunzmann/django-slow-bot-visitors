"""Every text of the template is translated into German and Spanish."""

import gettext
import re
from pathlib import Path

import pytest

import django_slow_bot_visitors

# the installed package: in the repository or in the wheel
PACKAGE = Path(django_slow_bot_visitors.__file__).parent


def texts() -> set[str]:
    """The texts of the templates, as gettext extracts them."""
    found = set()
    for path in (PACKAGE / "templates").rglob("*.html"):
        template = path.read_text()
        found |= set(re.findall(r'{% translate "([^"]+)" %}', template))
        found |= set(re.findall(r"{% translate '([^']+)' %}", template))
        blocks = re.findall(
            r"{% blocktranslate([^%]*)%}(.*?){% endblocktranslate %}", template, flags=re.S
        )
        for options, block in blocks:
            for part in block.split("{% plural %}"):
                if "trimmed" in options:
                    part = " ".join(line.strip() for line in part.splitlines() if line.strip())
                found.add(re.sub(r"{{ (\w+) }}", r"%(\1)s", part))
    return found


def entries(po: str, keyword: str) -> set[str]:
    """The texts of a keyword of a .po file, such as ``msgid``, also those of many lines."""
    found = set()
    for lines in re.findall(rf'^{keyword} ((?:".*"\n?)+)', po, flags=re.M):
        text = "".join(re.findall(r'^"(.*)"$', lines, flags=re.M))
        if text:
            found.add(text.replace('\\"', '"'))
    return found


@pytest.mark.parametrize("language", ["de", "es"])
def test_every_text_is_translated(language):
    po = (PACKAGE / "locale" / language / "LC_MESSAGES" / "django.po").read_text()
    ids = entries(po, "msgid") | entries(po, "msgid_plural")
    assert texts() - ids == set()
    assert not re.search(r'^msgstr(?:\[\d\])? ""\n\n', po + "\n", flags=re.M)
    with (PACKAGE / "locale" / language / "LC_MESSAGES" / "django.mo").open("rb") as mo:
        compiled = gettext.GNUTranslations(mo)._catalog
    keys = {key if isinstance(key, str) else key[0] for key in compiled}
    plurals = entries(po, "msgid_plural")  # by their singular
    assert texts() - plurals - keys == set(), "make messages"
