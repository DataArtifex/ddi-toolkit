# SPDX-FileCopyrightText: 2026 Data Artifex
# SPDX-License-Identifier: MIT

"""Validation profile definitions and runner for DDI-Codebook."""

from .docs import generate_builtin_profile_docs, profile_to_html, profile_to_markdown
from .models import (
    ProfileDefinition,
    ProfileMetadata,
    ProfileRule,
    ValidationProfile,
    ValidationSeverity,
)
from .runner import get_builtin_profile, list_builtin_profiles, load_profile, run_profile_rules

__all__ = [
    "ProfileDefinition",
    "ProfileMetadata",
    "ProfileRule",
    "ValidationProfile",
    "ValidationSeverity",
    "generate_builtin_profile_docs",
    "get_builtin_profile",
    "list_builtin_profiles",
    "load_profile",
    "profile_to_html",
    "profile_to_markdown",
    "run_profile_rules",
]
