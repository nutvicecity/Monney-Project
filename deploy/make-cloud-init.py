"""Print the droplet's cloud-init with the handler script and the deploy PUBLIC key filled in.
Usage: python3 deploy/make-cloud-init.py "ssh-ed25519 AAAA... comment" > user-data.yaml"""
import base64, pathlib, re, sys

key = sys.argv[1].strip()
if not re.fullmatch(r"ssh-(ed25519|rsa) [A-Za-z0-9+/=]+( [^\n\"']*)?", key):
    sys.exit("that does not look like a public key (ssh-ed25519 AAAA...)")
here = pathlib.Path(__file__).parent
handler = base64.b64encode((here / "bots-ssh.sh").read_bytes()).decode()
print((here / "bots-cloud-init.yaml").read_text().replace("__HANDLER_B64__", handler).replace("__PUBKEY__", key))
