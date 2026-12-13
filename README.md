# kconfig_tree

The Linux kernel is configured by choosing among several thousand options
-- which drivers to build, which features to include, how large a buffer
should be -- and the choices are saved in a file called `.config`. That
file records the values and nothing else: one `CONFIG_SOMETHING=y` line
after another, three to five thousand of them, in no order a person would
pick. Why an option is on, why another was deliberately left off, which
choice a hardware quirk forced: none of it has anywhere to go. Every
kernel update then adds options, removes others and changes defaults, and
a diff of two `.config` files shows what moved with none of the reasoning
behind what was there before.

kconfig_tree turns the configuration into a document you can keep. It
writes the options as a tree in the same menus `make menuconfig` shows,
each with its current value, and you write the reason for a choice as a
comment on that option's line. On every later run it rereads the kernel's
own `Kconfig` files and the current `.config`, rewrites the tree to match
them, and keeps every comment on the option it was written against. What
changed is reported, not merged silently: an option the kernel added and
nobody has looked at, an option the kernel removed, a value that is no
longer what the document says. Options you never want to see again go in
a second file and stay out of the way.

![kconfig_tree --show after a kernel update: the configuration as a
menuconfig-style tree with a rationale comment on each option, a kept stub
for a removed option, a notice for a new one, and a warning for a changed
value](doc/screenshot/after-update.svg)

## How it differs from what you would do without it

There is no close neighbour; what people use instead is the kernel's own
tooling and a `.config` or defconfig kept in version control.

- **A defconfig in git** records values, and commit messages are the only
  place a reason can go -- spread across history, not beside the option.
  kconfig_tree keeps the reason on the option's own line, in a tree read
  from top to bottom like the menu.
- **`scripts/diffconfig`** compares two `.config` files as a flat list of
  symbol names. kconfig_tree places every option in its menu, and shows up
  to three configurations side by side, one glyph column each, so two
  boards or two kernel versions can be read in one tree.
- **`make listnewconfig` and `olddefconfig`** tell you what the kernel
  added and fill it in with defaults, but keep no record of what you
  decided. kconfig_tree reports each newly active option that neither of
  its files tracks, warns when a value differs from what the document
  says, and rewrites the document so the next run agrees.
- **An option the kernel removes** vanishes from `.config` without a
  trace. If you had written a comment on it, kconfig_tree keeps it as a
  stub in its old place, with a warning, so the reasoning is not lost; an
  option nobody commented on is dropped quietly.
- **Configuration fragments** (`merge_config.sh`) are flat lists, and
  their comments stay wherever they were typed. kconfig_tree's comments
  move with their option whenever the tree is reordered, and
  `--emit-kconfig` prints the tracked options as a `.config` fragment
  when one is wanted.

It is one Python file using only the standard library, so it can be
copied into a kernel tree beside the configuration it documents.

## Requirements

Python 3.9 or later, standard library only.

## Use

Run it from the root of a kernel source tree, where `Kconfig` and `.config`
live.

```sh
python3 kconfig_tree.py --add-new-enabled   # first run: document every active option
python3 kconfig_tree.py                     # after a kernel update: refresh, report changes
python3 kconfig_tree.py --show              # view the tree, coloured on a terminal
python3 kconfig_tree.py --emit-kconfig > fragment.config
```

To hide an option for good, move its line from `kconfig_doc.txt` into
`kconfig_doc_suppressed.txt`. To bring it back, delete it from there. Both
files are rewritten in Kconfig order on every run, and your comments move
with the options they belong to.

If `.config2` or `.config3` exist beside `.config`, each option shows one
column per file.

`python3 kconfig_tree.py --help` lists every option. `project.md` covers the
file format, the merge rules and the design.

## Copyright

Copyright (C) 2026 Nabeel Sowan <nabeel@vibes.se>
