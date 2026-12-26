#!/usr/bin/env python3
"""Post-build identity gate, not a functional Windows acceptance test."""
from pathlib import Path
import argparse, configparser, hashlib, json, struct, sys, zipfile
def verify(src):
    root=src/"obj-aira"/"dist"
    # mach package stages the application in dist/<app>; dist/bin is the
    # compilation tree, which may not contain the packaged omni.ja.
    locations=[root/"aira",root/"firefox",root/"bin"]
    matches=[d for d in locations if (d/"aira.exe").is_file() and (d/"application.ini").is_file() and (d/"browser"/"omni.ja").is_file()]
    if not matches: raise RuntimeError("Packaged browser staging directory not found")
    bin=matches[0];exe=bin/"aira.exe";ini=bin/"application.ini"
    if not exe.is_file() or not ini.is_file(): raise RuntimeError("Native aira.exe/application.ini not built. Do not distribute.")
    with exe.open("rb") as f:
        head=f.read(64)
        if len(head)<64 or head[:2]!=b'MZ':raise RuntimeError("Not a Windows executable.")
        f.seek(struct.unpack_from("<I",head,60)[0]);sig=f.read(6)
        if sig!=b"PE\x00\x00\x64\x86":raise RuntimeError("Not a native Windows x64 executable.")
    c=configparser.ConfigParser(interpolation=None);c.read(ini,encoding="utf-8")
    if c["App"]["Vendor"]!="WS Brasil IC" or c["App"]["ID"]!="{eb8d92e2-8799-4916-9c83-972ee80dac4e}" or "aira" not in c["App"]["Name"].lower():raise RuntimeError("The native application identity was not changed.")
    found={}
    chrome=None
    chrome_document=None
    for jar in (bin/"browser"/"omni.ja",bin/"omni.ja"):
        if not jar.is_file():continue
        try:
            with zipfile.ZipFile(jar) as z:
                for n in z.namelist():
                    if n.endswith("/content/browser/aira-chrome.css"):
                        chrome=z.read(n)
                    if n.endswith("/content/browser/browser.xhtml"):
                        chrome_document=z.read(n)
                    if "/aira/" in n and n.endswith(("index.html","app.mjs","model.mjs","edition.mjs","style.css","aira.png")):
                        found[n.rsplit("/",1)[-1]]=z.read(n)
        except zipfile.BadZipFile:continue
    if set(found)!={"index.html","app.mjs","model.mjs","edition.mjs","style.css","aira.png"}:raise RuntimeError("The integrated page was not found in the packaged browser. Do not distribute.")
    for name,data in found.items():
        if data!=(src/"browser/base/content/aira"/name).read_bytes():raise RuntimeError("Packaged native page differs from expected source: "+name)
    if chrome!=(src/"browser/base/content/aira-chrome.css").read_bytes():
        raise RuntimeError("Native Áira chrome stylesheet missing or different")
    if not chrome_document or b"chrome://browser/content/aira-chrome.css" not in chrome_document:
        raise RuntimeError("Native browser window does not load Áira stylesheet")
    print("Native x64 executable, distinct app ID/vendor/name, packaged home and browser stylesheet confirmed.")
    return root
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("source",type=Path);args=a.parse_args()
    try:verify(args.source.resolve())
    except (RuntimeError,OSError,KeyError,ValueError) as e:sys.exit(str(e))

