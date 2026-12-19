# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import builtins
import os
import sys
from collections.abc import Callable
from typing import Any, cast

# Add Any to builtins to fix Sphinx napoleon bug where Any is not defined
builtins.__dict__["Any"] = Any

# Patch Napoleon's _skip_member BEFORE Napoleon's setup() registers it.
# Sphinx calls all autodoc-skip-member handlers regardless of what previous
# ones return, so Napoleon's handler still runs even when ours returns True.
# In Sphinx 9.1.0, Napoleon's _skip_member crashes when introspecting
# Pydantic v2 internal attributes like __pydantic_extra__.
try:
    import sphinx.ext.napoleon as _napoleon_ext

    _original_napoleon_skip = cast(
        Callable[[Any, str, str, Any, bool, Any], bool] | None,
        getattr(_napoleon_ext, "_skip_member", None),
    )

    def _safe_napoleon_skip(
        app: Any,
        what: str,
        name: str,
        obj: Any,
        skip: bool,
        options: Any,
    ) -> bool:
        """Safe wrapper around Napoleon's _skip_member that handles Pydantic internals."""
        if name.startswith("__pydantic_"):
            return True
        if _original_napoleon_skip is None:
            return skip
        try:
            return _original_napoleon_skip(app, what, name, obj, skip, options)
        except Exception:
            return True

    _napoleon_ext._skip_member = _safe_napoleon_skip
except Exception:
    pass  # If Napoleon isn't available, nothing to patch

sys.path.insert(0, os.path.abspath("../../src"))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = "Data Artifex DDI Toolkit"
copyright = "2024-2026, Pascal L.G.A. Heus"
author = "Pascal Heus"
release = "0.3.0"
version = "0.3.0"

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx.ext.todo",
    "sphinx.ext.autosummary",
    "sphinx.ext.coverage",
    "myst_parser",
]

# Autodoc configuration
autodoc_default_options = {
    "members": True,
    "undoc-members": True,
    "show-inheritance": True,
    "special-members": "__init__",
}

# Mock imports for problematic modules
autodoc_mock_imports = [
    "dartfx.rdf",
    "rdflib",
    "lxml",
    "dartfx.ddi.ddicdi.specification",
]

# Skip autodoc errors for modules that can't be imported
autodoc_typehints = "description"
autodoc_typehints_description_target = "documented"

# Suppress warnings for missing or mocked modules
suppress_warnings = ["autodoc.import_error", "autodoc.mocked_object"]

# Napoleon configuration
napoleon_google_docstring = True
napoleon_numpy_docstring = True
napoleon_include_init_with_doc = False
napoleon_include_private_with_doc = False

# Intersphinx mapping
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "pydantic": ("https://docs.pydantic.dev/latest/", None),
    "rdflib": ("https://rdflib.readthedocs.io/en/stable/", None),
}

# Todo extension
todo_include_todos = True

templates_path = ["_templates"]
exclude_patterns: list[str] = []

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "sphinx_rtd_theme"
html_static_path = ["_static"]
html_theme_options = {
    "navigation_depth": 4,
    "collapse_navigation": False,
    "sticky_navigation": True,
    "includehidden": True,
    "titles_only": False,
}

# Add custom CSS
html_css_files = [
    "custom.css",
]

# -- Options for LaTeX output ------------------------------------------------
latex_elements = {
    "papersize": "letterpaper",
    "pointsize": "10pt",
    "preamble": r"""
\DeclareUnicodeCharacter{2190}{\ensuremath{\leftarrow}}
\DeclareUnicodeCharacter{2192}{\ensuremath{\rightarrow}}
\DeclareUnicodeCharacter{2193}{\ensuremath{\downarrow}}
\DeclareUnicodeCharacter{2194}{\ensuremath{\leftrightarrow}}
\DeclareUnicodeCharacter{00B2}{\ensuremath{^2}}
\DeclareUnicodeCharacter{00BD}{\ensuremath{1/2}}
\DeclareUnicodeCharacter{FB01}{fi}
""",
}

# -- Custom Setup -----------------------------------------------------------


def setup(app: Any) -> None:
    """
    Custom Sphinx setup to handle Pydantic internal attributes and generate profile docs.
    """

    def skip_pydantic_members(
        _app: Any,
        _what: str,
        name: str,
        _obj: Any,
        skip: bool,
        _options: Any,
    ) -> bool:
        # Skip Pydantic internal attributes that cause issues with Sphinx inspection
        # particularly when using mock imports or advanced type hints
        if name.startswith("__pydantic_"):
            return True
        return skip

    def build_profile_docs(_app: Any) -> None:
        from pathlib import Path

        from dartfx.ddi.ddicodebook.profiles import generate_builtin_profile_docs

        generate_builtin_profile_docs(Path(__file__).parent / "profiles")

    # Connect with high priority (lower number) to run before other handlers
    app.connect("autodoc-skip-member", skip_pydantic_members, priority=100)
    app.connect("builder-inited", build_profile_docs)
