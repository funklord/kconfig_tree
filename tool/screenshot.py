#!/usr/bin/env python3
"""The README's picture of kconfig_tree at work: `make screenshots`.

Builds a small demo kernel tree in a temporary directory -- a Kconfig, a
.config and an annotated kconfig_doc.txt, all invented here -- then plays
a kernel update on it: one option disappears, one appears, one value
moves. It runs this tree's kconfig_tree.py --show under a pseudo-terminal,
so the tool colours its output exactly as it would for a person, and
renders what it printed as SVG: text rather than pixels, a few kilobytes,
readable in a diff, sharp at any zoom, drawn by GitHub like any image.
Regenerate when the output changes visibly, not per build: the file is
replaced, never versioned beside the last.

Bounded: the run has a wall-clock limit and an output cap, and the
temporary tree is removed with the process. Stdlib only, like the tool.
The renderer follows apt-emerge's tool/screenshot.py.
"""

import html
import os
import pty
import re
import select
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(ROOT, "kconfig_tree.py")
OUT = os.path.join(ROOT, "doc", "screenshot")

# The kernel before the update. SYSFS_DEPRECATED goes in the update and
# SCHED_CLASS_EXT arrives, so the picture shows both reports.
KCONFIG_BEFORE = """\
mainmenu "Linux/arm64 Kernel Configuration"
menu "General setup"
config SYSVIPC
	bool "System V IPC"
config IKCONFIG
	tristate "Kernel .config support"
config LOG_BUF_SHIFT
	int "Kernel log buffer size (16 => 64KB, 17 => 128KB)"
config SYSFS_DEPRECATED
	bool "Enable deprecated sysfs features"
endmenu
menu "Kernel Features"
choice
	prompt "Page size"
config ARM64_4K_PAGES
	bool "4KB"
config ARM64_64K_PAGES
	bool "64KB"
endchoice
endmenu
menuconfig NET
	bool "Networking support"
if NET
config PACKET
	tristate "Packet socket"
config UNIX
	tristate "Unix domain sockets"
endif
"""

KCONFIG_AFTER = KCONFIG_BEFORE.replace(
        'config SYSFS_DEPRECATED\n\tbool "Enable deprecated sysfs features"\n',
        'config SCHED_CLASS_EXT\n\tbool "Extensible Scheduling Class"\n')

CONFIG_BEFORE = """\
CONFIG_SYSVIPC=y
CONFIG_IKCONFIG=m
CONFIG_LOG_BUF_SHIFT=17
# CONFIG_SYSFS_DEPRECATED is not set
CONFIG_ARM64_4K_PAGES=y
# CONFIG_ARM64_64K_PAGES is not set
CONFIG_NET=y
CONFIG_PACKET=y
CONFIG_UNIX=y
"""

CONFIG_AFTER = (CONFIG_BEFORE
                .replace("CONFIG_LOG_BUF_SHIFT=17", "CONFIG_LOG_BUF_SHIFT=18")
                .replace("# CONFIG_SYSFS_DEPRECATED is not set\n",
                         "CONFIG_SCHED_CLASS_EXT=y\n"))

# What somebody wrote against each option, the reason the file exists.
RATIONALE = {
	"SYSVIPC":          "systemd and D-Bus need it",
	"IKCONFIG":         "a module: read it on demand",
	"LOG_BUF_SHIFT":    "128 KiB holds a full boot log on this board",
	"SYSFS_DEPRECATED": "off: udev refuses to start with it",
	"ARM64_4K_PAGES":   "4K: the vendor GPU blob assumes it",
	"ARM64_64K_PAGES":  "fewer TLB misses, but breaks the blob",
	"PACKET":           "the DHCP client needs raw sockets",
}

# name, command line shown, argv
SCENES = [
	("after-update", "python3 kconfig_tree.py --show", ["--show"]),
]

# xterm's 16 colours, as most dark terminal themes draw them
PALETTE = ["#000000", "#cd3131", "#0dbc79", "#e5e510", "#2472c8", "#bc3fbc",
           "#11a8cd", "#e5e5e5", "#666666", "#f14c4c", "#23d18b", "#f5f543",
           "#3b8eea", "#d670d6", "#29b8db", "#ffffff"]
FG, BG = "#d4d4d4", "#1e1e1e"
FONT, CHAR_W, LINE_H, PAD = 14, 8.43, 18, 16


def run(cwd, argv, limit=1 << 20, timeout=60):
	"""Run the tool under a pty in cwd; return (output, exit code).

	A pty, not a pipe, because the tool colours only a terminal.
	"""
	pid, fd = pty.fork()
	if pid == 0:
		try:
			os.chdir(cwd)
			os.environ.pop("NO_COLOR", None)
			os.environ["TERM"] = "xterm-256color"
			os.execv(sys.executable, [sys.executable, TOOL] + argv)
		finally:
			os._exit(127)
	out = bytearray()
	deadline = time.monotonic() + timeout
	while len(out) < limit:
		left = deadline - time.monotonic()
		if left <= 0:
			os.kill(pid, 9)
			os.waitpid(pid, 0)
			os.close(fd)
			raise RuntimeError(f"kconfig_tree {' '.join(argv)}: "
			                   f"no end in {timeout}s")
		ready, _, _ = select.select([fd], [], [], left)
		if not ready:
			continue
		try:
			chunk = os.read(fd, 65536)
		except OSError:         # EIO: the child closed the terminal
			break
		if not chunk:
			break
		out += chunk
	os.close(fd)
	_, status = os.waitpid(pid, 0)
	return out.decode("utf-8", "replace"), os.waitstatus_to_exitcode(status)


def demo_tree(root):
	"""Write the demo tree before the update, annotated, then update it."""
	def write(name, text):
		with open(os.path.join(root, name), "w", encoding="utf-8") as f:
			f.write(text)

	write("Kconfig", KCONFIG_BEFORE)
	write(".config", CONFIG_BEFORE)
	text, rc = run(root, ["--add-new", "--no-color"])
	if rc != 0:
		sys.stderr.write(text)
		sys.exit(f"screenshot: the demo doc was not written (exit {rc})")
	doc_path = os.path.join(root, "kconfig_doc.txt")
	with open(doc_path, encoding="utf-8") as f:
		lines = f.read().splitlines()
	annotated = []
	for line in lines:
		m = re.search(r"\(([A-Z0-9_]+)\)", line)
		if m and m[1] in RATIONALE:
			line += " # " + RATIONALE[m[1]]
		annotated.append(line)
	for sym in RATIONALE:
		if not any(f"({sym})" in line for line in annotated):
			sys.exit(f"screenshot: {sym} is not in the demo doc")
	write("kconfig_doc.txt", "\n".join(annotated) + "\n")
	write("Kconfig", KCONFIG_AFTER)
	write(".config", CONFIG_AFTER)


def spans(line):
	"""Split one line at its SGR sequences: [(text, colour, bold)]."""
	out, fg, bold = [], None, False
	for part in re.split(r"(\x1b\[[0-9;]*m)", line):
		m = re.fullmatch(r"\x1b\[([0-9;]*)m", part)
		if not m:
			if part:
				out.append((part, fg, bold))
			continue
		for code in [int(c) if c else 0 for c in m[1].split(";")]:
			if code == 0:
				fg, bold = None, False
			elif code == 1:
				bold = True
			elif code == 22:
				bold = False
			elif 30 <= code <= 37:
				fg = code - 30
			elif 90 <= code <= 97:
				fg = code - 90 + 8
			elif code == 39:
				fg = None
	return out


def svg(title, alt, text):
	text = re.sub(r"\x1b\[[0-9;]*[A-LN-Za-ln-z]", "", text)   # not SGR
	lines = ["$ " + title] + [l.split("\r")[-1] for l in
	                          text.replace("\r\n", "\n").rstrip("\n").split("\n")]
	cols = max(len(re.sub(r"\x1b\[[0-9;]*m", "", l)) for l in lines)
	w = int(cols * CHAR_W + 2 * PAD)
	h = len(lines) * LINE_H + 2 * PAD
	body = []
	for i, line in enumerate(lines):
		y = PAD + (i + 1) * LINE_H - 4
		parts = [(line[2:], None, True)] if i == 0 else spans(line)
		if i == 0:
			parts.insert(0, ("$ ", 2, True))
		tspans = []
		for t, fg, bold in parts:
			if fg is None:
				colour = FG
			elif bold and fg < 8:
				colour = PALETTE[fg + 8]
			else:
				colour = PALETTE[fg]
			weight = ' font-weight="bold"' if bold else ""
			tspans.append(f'<tspan fill="{colour}"{weight}>'
			              f'{html.escape(t)}</tspan>')
		body.append(f'<text x="{PAD}" y="{y}" xml:space="preserve">'
		            + "".join(tspans) + "</text>")
	return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" '
	        f'height="{h}" viewBox="0 0 {w} {h}" role="img">\n'
	        f'<title>{html.escape(alt)}</title>\n'
	        f'<rect width="100%" height="100%" rx="6" fill="{BG}"/>\n'
	        f'<g font-family="DejaVu Sans Mono, Menlo, Consolas, monospace" '
	        f'font-size="{FONT}">\n' + "\n".join(body) + "\n</g>\n</svg>\n")


ALT = ("kconfig_tree --show after a kernel update: the configuration as a "
       "menuconfig-style tree with a rationale comment on each option, a "
       "kept stub for a removed option, a notice for a new one, and a "
       "warning for a changed value")


def main():
	os.makedirs(OUT, exist_ok=True)
	with tempfile.TemporaryDirectory(prefix="kconfig-tree-demo-") as root:
		demo_tree(root)
		for name, title, argv in SCENES:
			text, rc = run(root, argv)
			if rc != 0:
				sys.stderr.write(text)
				sys.exit(f"screenshot {name}: kconfig_tree exited {rc}")
			path = os.path.join(OUT, name + ".svg")
			with open(path + ".new", "w", encoding="utf-8") as f:
				f.write(svg(title, ALT, text))
			os.replace(path + ".new", path)
			print(f"wrote {os.path.relpath(path, ROOT)}")


if __name__ == "__main__":
	main()
