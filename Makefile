# kconfig_tree -- the program is one Python file and needs no build. This
# Makefile runs the checks and installs the git hook.

PYTHON ?= python3

.PHONY: all check test style style-source style-tool style-docs hooks help \
        screenshots

all:
	@:

help:
	@echo 'Targets:'
	@echo '  check  style, then the tests'
	@echo '  style  the indentation and whitespace gate'
	@echo '  hooks  install the commit-msg hook from tool/hooks/'
	@echo '  screenshots  the README picture, from a run of this tree'\''s tool'

check: style test

# The tool's own suite, then the gate's, which travels with the gate.
test:
	$(PYTHON) test_kconfig_tree.py
	$(PYTHON) tool/test_style_gate.py

# The indentation and whitespace gate, shared verbatim with the sibling
# projects; `docs` additionally holds project.md to the tree it describes.
style: style-tool style-source style-docs

# The style gate's own suite, run ahead of the gate's verdict. A checker
# that has stopped inspecting anything passes exactly as loudly as one
# that works, so its pass is worth reading only once its suite has.
# tool/test_style_gate.py arrives beside tool/style_gate.py and was
# carried here unrun until 2026-11-12, on the holder's word.
style-tool:
	$(PYTHON) tool/test_style_gate.py

style-source:
	$(PYTHON) tool/style_gate.py check

style-docs:
	$(PYTHON) tool/style_gate.py docs

# The README's picture: this tree's kconfig_tree.py run under a pty on an
# invented demo kernel tree, rendered as SVG into doc/screenshot/. Run it
# when the output changes visibly, not per build.
screenshots:
	$(PYTHON) tool/screenshot.py

hooks:
	@if ! command -v git >/dev/null 2>&1; then \
		echo "hooks: git is not installed, so there is nowhere to install to." >&2; \
		exit 1; \
	fi; \
	dir=$$(git rev-parse --git-common-dir 2>/dev/null); \
	if [ -z "$$dir" ]; then \
		echo "hooks: not a git repository, so there is nowhere to install to." >&2; \
		exit 1; \
	fi; \
	set -e; \
	mkdir -p "$$dir/hooks"; \
	install -m 0755 tool/hooks/commit-msg "$$dir/hooks/commit-msg"; \
	echo "hooks: commit-msg installed from tool/hooks/ into $$dir/hooks/"
