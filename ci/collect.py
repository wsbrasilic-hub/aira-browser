"""Collect only a full offline installer following static identity validation.
The runner must have produced a fresh build. Not a signed/production release."""
import hashlib, json, shutil, sys, zipfile
from pathlib import Path

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()
def main(src, out):
    dist=src/"obj-aira"/"dist"
    candidates=[p for p in dist.rglob("*.exe") if p.name.lower().endswith("installer.exe") and "stub" not in p.name.lower() and p.stat().st_size>10_000_000]
    if len(candidates)!=1:
        raise RuntimeError(f"Expected one full installer, found {len(candidates)}: {candidates}")
    manifest=json.loads((src/"aira-build-manifest.json").read_text(encoding="utf-8"))
    if manifest["edition"]!="clean": raise RuntimeError("Public pipeline accepts only the clean edition")
    out.mkdir(parents=True,exist_ok=False)
    target=out/"Aira_Browser_8_4_RC_Windows_x64.exe"
    shutil.copy2(candidates[0],target)
    shutil.copy2(src/"aira-build-manifest.json",out/"source-manifest.json")
    # Supply corresponding modified files and upstream revision for license review.
    with zipfile.ZipFile(out/"modificacoes-fonte.zip","w",zipfile.ZIP_DEFLATED) as z:
        for path,digest in manifest["files"].items():
            full=src/path
            if sha(full)!=digest: raise RuntimeError("Modified source differs from manifest: "+path)
            z.write(full,path)
    (out/"SHA256SUMS.txt").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(out.iterdir())),encoding="utf-8")
    (out/"NAO-USAR-EM-PRODUCAO.txt").write_text(
        "CANDIDATA DE ENGENHARIA 8.4 RC: sem assinatura, sem canal automático autenticado, "
        "sem homologação de compatibilidade ou isolamento de segurança entre usuários do mesmo Windows. Não use em computadores de atendimento ou contas reais.\n",
        encoding="utf-8")
    print("Offline installer collected after native smoke gate; full compatibility and security review still required.")
if __name__=='__main__': main(Path(sys.argv[1]),Path(sys.argv[2]))

