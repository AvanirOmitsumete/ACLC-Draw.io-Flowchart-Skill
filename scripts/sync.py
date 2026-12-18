"""Copy the master flowchart to its second copy (config key "docsCopy"), byte for byte.
The master is the only file you edit. If no docsCopy is configured there is nothing to do."""
import os
import shutil
import xml.etree.ElementTree as ET

import fclib as L

cfg = L.load_config()
if not cfg["docs_abs"]:
    raise SystemExit("No docsCopy in %s; nothing to sync." % cfg["config_path"])
text = L.read_text(cfg["master_abs"])
ET.fromstring(text)  # refuse to copy a broken file
if "<diagram" not in text:
    raise SystemExit("master looks empty; not copying")
os.makedirs(os.path.dirname(cfg["docs_abs"]), exist_ok=True)
shutil.copyfile(cfg["master_abs"], cfg["docs_abs"])
assert L.read_text(cfg["docs_abs"]) == text
print("copied master -> %s (identical)" % cfg["docsCopy"])
