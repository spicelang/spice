"""Generators for the synthetic compile-time benchmarks. Each generator writes the sources of a program into a directory and
returns the path of its main source file. The output only depends on the scale, so that the benchmarks are reproducible.

The Spice code is rendered from the Jinja2 templates in benchmark/templates/ (the same setup as the code generators in
tools/gen/templating.py; Jinja2 is pinned in tools/gen/requirements.txt). Jinja2 is imported on first use, so that
run-benchmarks.py also works without it, as long as no generated benchmark is run.

Settings of the environment:
  - trim_blocks and lstrip_blocks: a line that only holds a block tag (`{% for %}`, `{% endfor %}`, ...) produces no output
  - keep_trailing_newline: the template decides how the file ends
  - StrictUndefined: a misspelled variable fails the generation instead of rendering as an empty string
  - comment delimiters `{##` and `##}`: Jinja's default `{#` can occur in Spice code
  - no autoescape: the output is source code, not HTML
"""
from functools import cache
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


@cache
def _environment():
    try:
        import jinja2
    except ImportError:
        raise SystemExit("The benchmark generators need Jinja2: pip install -r tools/gen/requirements.txt") from None
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        comment_start_string="{##",
        comment_end_string="##}",
    )


def _render(template: str, path: Path, **context: object) -> Path:
    """Renders benchmark/templates/<template> with the context into the file at 'path'"""
    path.write_text(_environment().get_template(template).render(**context))
    return path


def many_instantiations(out_dir: Path, scale: int) -> Path:
    """'scale' struct types, each used with a generic struct, a generic function and a Vector"""
    return _render("many-instantiations.spice.j2", out_dir / "source.spice", scale=scale)


def deep_imports(out_dir: Path, scale: int) -> Path:
    """A chain of 'scale' source files, each importing the next one"""
    for i in range(scale):
        _render("deep-imports-module.spice.j2", out_dir / f"module{i}.spice", index=i, scale=scale)
    return _render("deep-imports-main.spice.j2", out_dir / "source.spice")


def large_function(out_dir: Path, scale: int) -> Path:
    """One function with 'scale' blocks of statements"""
    return _render("large-function.spice.j2", out_dir / "source.spice", scale=scale)
