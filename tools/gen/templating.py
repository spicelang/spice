"""Jinja2 environment of the code generators (media/specs/compiler-reimplementation.md, section 6.6).

A generator keeps the parsing and validation of its definition and the derived facts in Python, and renders the Spice text from
a template in tools/gen/templates/. The templates read like the output: the Spice code with `{{ value }}` holes and
`{% for %}` / `{% if %}` blocks around them.

Settings:
  - trim_blocks and lstrip_blocks: a line that only holds a block tag (`{% for %}`, `{% endfor %}`, ...) produces no output
  - keep_trailing_newline: the template decides how the file ends
  - StrictUndefined: a misspelled variable fails the generation instead of rendering as an empty string
  - comment delimiters `{##` and `##}`: Jinja's default `{#` can occur in Spice code
  - no autoescape: the output is source code, not HTML
"""
from __future__ import annotations

from pathlib import Path

import jinja2

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
    undefined=jinja2.StrictUndefined,
    comment_start_string="{##",
    comment_end_string="##}",
)


def render(template: str, **context: object) -> str:
    """Renders tools/gen/templates/<template> with the context."""
    return _env.get_template(template).render(**context)
