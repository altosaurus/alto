"""
The glossary screen: a searchable list of terms beside each entry's
definition, playable example, and related activities. The entries
themselves are in `alto.glossary` and `alto.terms`.

`GlossaryPage` is re-exported here, so the window and tests import it
from `alto.ui.glossary`.

Examples
--------
>>> from alto.ui.glossary import GlossaryPage
>>> from alto.ui.glossary.page import GlossaryPage as Defined
>>> GlossaryPage is Defined
True
"""

from alto.ui.glossary.page import GlossaryPage

__all__ = ["GlossaryPage"]
