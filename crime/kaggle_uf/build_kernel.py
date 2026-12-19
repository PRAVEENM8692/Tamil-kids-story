"""Assembles one kernel script: head + notebook cells (2,4,6,8,10) + model cache + headless tail. Usage: build_kernel.py OUT CFG_JSON"""
import sys, json, textwrap, pathlib
d = pathlib.Path(__file__).parent; c = d / "cells"
rd = lambda p: p.read_text()
cfg = json.loads(sys.argv[2])
head = rd(d / "head.py").replace("cfg = {}  # __CFG__", "cfg = " + json.dumps(cfg))
tail = rd(d / "tail.py").replace("# @@EXCERPT@@", rd(c / "studio_excerpt.py"))
parts = [head, rd(c / "c02.py"), rd(c / "c04.py"), rd(c / "c06.py"), rd(c / "c08.py"), rd(d / "mid_cache.py"),
         "if not CACHED:\n" + textwrap.indent(rd(c / "c10.py"), "    ") + "\n" + textwrap.indent(rd(d / "after_download.py"), "    ") + "\nelse:\n    UPLOAD_THREAD = None",
         tail]
pathlib.Path(sys.argv[1]).write_text("\n\n".join(parts))
