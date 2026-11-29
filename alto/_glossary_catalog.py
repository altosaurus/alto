"""Read authoring files in a source checkout or editable install."""

from alto.glossary import GLOSSARY_DIR, load_glossary

ENTRIES = load_glossary(GLOSSARY_DIR)
