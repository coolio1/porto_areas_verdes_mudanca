"""Traz as cópias da base da App do VPS para o PC, fora do OneDrive (só lê no servidor).
Uso: python deploy/trazer_copias.py   (variável PV_VPS = utilizador@ip do VPS; o IP não vai para o repo, que é público)"""
import os, subprocess, sys
from pathlib import Path

VPS = os.environ["PV_VPS"]
CHAVE = os.environ.get("PV_VPS_CHAVE", str(Path.home() / ".ssh" / "hetzner_recolha"))
DESTINO = Path(os.environ.get("PV_COPIAS", Path.home() / "Dados" / "porto_verde_copias"))

DESTINO.mkdir(parents=True, exist_ok=True)
r = subprocess.run(["scp", "-i", CHAVE, "-r", f"{VPS}:/var/lib/pvapi/copias/.", str(DESTINO)])
print("copias em", DESTINO, "->", sorted(p.name for p in DESTINO.glob("*.db"))[-3:])
sys.exit(r.returncode)
