#!/usr/bin/env python3
"""Build the web page's data from the doc's markdown export.

Usage: python3 build_audio.py doc.md outdir [password]
Writes outdir/doc.txt (the markdown with the author's name removed) and
outdir/audio/<n>.mp3, one Norwegian recording per "## " section, in doc order.
With a password, each of those is then replaced by an encrypted copy the page
decrypts in the browser: doc.enc.txt and audio/<n>.enc.txt (base64 of a 12-byte
IV + AES-256-GCM ciphertext; key = PBKDF2-SHA256(password, SALT, ITER)).
The password is normalised as the page does: lower case, no whitespace.

Needs: pip install piper-tts, ffmpeg, and the Piper voice files
no_NO-talesyntese-medium.onnx and .onnx.json next to this script or in the cwd, from
https://huggingface.co/rhasspy/piper-voices/resolve/main/no/no_NO/talesyntese/medium/
"""
import os, re, subprocess, sys

src, out = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
model = next(p for p in (os.path.join(d, "no_NO-talesyntese-medium.onnx") for d in (os.getcwd(), here)) if os.path.exists(p))
os.makedirs(os.path.join(out, "audio"), exist_ok=True)

lines = open(src, encoding="utf8").read().split("\n")
# Byline (first non-empty line after the title): keep the date, drop "· @Name".
for i, l in enumerate(lines):
    if l.strip() and not l.startswith("#"):
        lines[i] = re.sub(r"\s*·.*$", "", l)
        break
open(os.path.join(out, "doc.txt"), "w", encoding="utf8").write("\n".join(lines))

def plain(s):
    s = re.sub(r"\\([.*_#@|\-])", r"\1", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    return s.strip()

def cells(l):
    return [c.strip() for c in re.split(r"(?<!\\)\|", l.strip().strip("|"))]

def speakable(s):
    s = s.replace(" %", " prosent").replace("%", " prosent").replace("–", ", ").replace("·", ",")
    s = s.replace("KI-", "K I-").replace("f.eks.", "for eksempel").replace("ca.", "cirka")
    return s if re.search(r"[.!?:]$", s) else s + "."

sections, cur, i = [], None, 0
while i < len(lines):
    l = lines[i]
    if not l.strip():
        i += 1; continue
    m = re.match(r"^#{2,3}\s+(.*)", l)
    if m:
        cur = [plain(m.group(1))]; sections.append(cur); i += 1; continue
    if cur is None:
        i += 1; continue
    if l.startswith("|"):
        head = cells(l); i += 2
        while i < len(lines) and lines[i].startswith("|"):
            c = cells(lines[i]); i += 1
            parts = [plain(c[0])]
            for k in range(1, len(c)):
                h = plain(head[k]) if k < len(head) else ""
                if not c[k] or re.match(r"^(kilde|kilder|source)$", h, re.I):
                    continue
                parts.append((h + ": " if len(head) > 2 else "") + plain(c[k]))
            cur.append(" ".join(speakable(p) for p in parts))
        continue
    cur.append(plain(re.sub(r"^[-*]\s+", "", l))); i += 1

for n, sec in enumerate(sections):
    text = "\n".join(speakable(t) for t in sec if t)
    wav = os.path.join(out, "audio", f"{n}.wav"); mp3 = wav[:-3] + "mp3"
    subprocess.run([sys.executable, "-m", "piper", "-m", model, "-f", wav, "--length-scale", "1.1", "--sentence-silence", "0.5"],
                   input=text.encode("utf8"), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "48k", mp3], check=True)
    os.remove(wav)
    print(n, sec[0], os.path.getsize(mp3) // 1024, "KB")

if len(sys.argv) > 3:
    import base64, hashlib
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    SALT, ITER = b"glaukomnytt-v1", 600000          # must match index.html
    pw = re.sub(r"\s+", "", sys.argv[3].lower()).encode("utf8")
    aes = AESGCM(hashlib.pbkdf2_hmac("sha256", pw, SALT, ITER, 32))
    def seal(path):
        iv = os.urandom(12)
        data = iv + aes.encrypt(iv, open(path, "rb").read(), None)
        open(re.sub(r"\.(txt|mp3)$", ".enc.txt", path), "wb").write(base64.b64encode(data))
        os.remove(path)
    seal(os.path.join(out, "doc.txt"))
    for n in range(len(sections)):
        seal(os.path.join(out, "audio", f"{n}.mp3"))
    print("encrypted", len(sections) + 1, "files")
