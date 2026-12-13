"""Every text of the template is translated into German and Spanish."""

import gettext
import re
from pathlib import Path

import pytest

import slow_bot_visitors

# the installed package: in the repository or in the wheel
PACKAGE = Path(slow_bot_visitors.__file__).parent


def texts() -> set[str]:
    """The texts of the template, as gettext extracts them."""
    template = (PACKAGE / "templates" / "slow_bot_visitors" / "refused.html").read_text()
    found = set(re.findall(r'{% translate "([^"]+)" %}', template))
    for block in re.findall(r"{% blocktranslate[^%]*%}(.*?){% endblocktranslate %}", template):
        for part in block.split("{% plural %}"):
            found.add(re.sub(r"{{ (\w+) }}", r"%(\1)s", part))
    return found


@pytest.mark.parametrize("language", ["de", "es"])
def test_every_text_is_translated(language):
    po = (PACKAGE / "locale" / language / "LC_MESSAGES" / "django.po").read_text()
    ids = set(re.findall(r'^msgid(?:_plural)? "(.+)"$', po, flags=re.M))
    assert texts() - ids == set()
    assert not re.search(r'^msgstr(?:\[\d\])? ""\n\n', po + "\n", flags=re.M)
    with (PACKAGE / "locale" / language / "LC_MESSAGES" / "django.mo").open("rb") as mo:
        compiled = gettext.GNUTranslations(mo)._catalog
    keys = {key if isinstance(key, str) else key[0] for key in compiled}
    plurals = set(re.findall(r'^msgid_plural "(.+)"$', po, flags=re.M))  # by their singular
    assert texts() - plurals - keys == set(), "make messages"
