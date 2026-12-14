"""Sphinx settings for the vBase tools documentation."""

# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import sys

sys.path.insert(0, os.path.abspath(".."))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

# Sphinx loads these settings by their exact lowercase names.
# pylint: disable=invalid-name
project = "vbase-py-tools"
copyright = "2023-2026, PIT Labs Inc."  # pylint: disable=redefined-builtin
author = "PIT Labs Inc."
# pylint: enable=invalid-name

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "myst_parser",
    "sphinx_argparse_cli",
    "sphinx.ext.duration",
    "sphinx.ext.doctest",
    "sphinx.ext.autodoc",
    "sphinx_markdown_builder",
]

# Hide the Sphinx footer text.
# pylint: disable=invalid-name
html_show_sphinx = False
html_show_sourcelink = False
# pylint: enable=invalid-name

html_theme_options = {
    "show_powered_by": "False",
}
