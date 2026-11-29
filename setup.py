"""Generate the built-in glossary when setuptools stages a wheel."""

import subprocess
import sys
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPy(build_py):
    """Replace the source catalog loader in regular wheel builds."""

    def run(self) -> None:
        """Build Alto and generate its installed glossary catalog."""
        super().run()
        if not self.editable_mode:
            output = Path(self.build_lib) / "alto" / "_glossary_catalog.py"
            subprocess.run(
                [sys.executable, "-m", "scripts.build_glossary", str(output)],
                check=True,
            )


setup(cmdclass={"build_py": BuildPy})
