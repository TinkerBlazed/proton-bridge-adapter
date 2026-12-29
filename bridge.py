"""Local, credential-safe Proton Mail Bridge adapter. No remote listener."""
import argparse, ctypes, datetime, email, getpass, hashlib, hmac, imaplib, json, os, re, smtplib, ssl, subprocess, sys, uuid, warnings
from ctypes import wintypes
from email import policy
from email.message import EmailMessage
from email.utils import getaddresses
from pathlib import Path

STATE=Path(os.environ.get("PROTON_BRIDGE_ADAPTER_STATE",str(Path(os.environ["LOCALAPPDATA"])/"Jarvis"/"ProtonBridge")))
CONFIG=STATE/"connection.json"
CREDS=STATE/"credentials.dpapi"
HOST="127.0.0.1"

class Blob(ctypes.Structure):
    _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]

def credentials():
    encrypted=CREDS.read_bytes()
    buf=(ctypes.c_ubyte*len(encrypted)).from_buffer_copy(encrypted)
    source=Blob(len(encrypted),buf); out=Blob()
    crypt=ctypes.WinDLL("crypt32",use_last_error=True)
    crypt.CryptUnprotectData.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    crypt.CryptUnprotectData.restype=wintypes.BOOL
    if not crypt.CryptUnprotectData(ctypes.byref(source),None,None,None,None,1,ctypes.byref(out)):
        raise RuntimeError("Cannot decrypt current-user Bridge credentials.")
    kernel=ctypes.WinDLL("kernel32")
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    try:return json.loads(ctypes.string_at(out.pbData,out.cbData))
    finally:
        ctypes.memset(out.pbData,0,out.cbData);kernel.LocalFree(out.pbData)

def protect_credentials(secret):
    """Encrypt the JSON bytes using DPAPI CurrentUser with no UI."""
    raw=bytearray(json.dumps(secret,separators=(",",":")).encode("utf-8"))
    buf=(ctypes.c_ubyte*len(raw)).from_buffer(raw)
    source=Blob(len(raw),buf); out=Blob()
    crypt=ctypes.WinDLL("crypt32",use_last_error=True)
    crypt.CryptProtectData.argtypes=[ctypes.POINTER(Blob),ctypes.c_wchar_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    crypt.CryptProtectData.restype=wintypes.BOOL
    kernel=ctypes.WinDLL("kernel32")
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    try:
        if not crypt.CryptProtectData(ctypes.byref(source),None,None,None,None,1,ctypes.byref(out)):
            raise RuntimeError("Cannot encrypt Bridge mailbox credentials.")
        return ctypes.string_at(out.pbData,out.cbData)
    finally:
        ctypes.memset(buf,0,len(raw))
        if out.pbData:kernel.LocalFree(out.pbData)


def setup(args):
    # Setup is explicit and never replaces an existing enrollment.
    global STATE,CONFIG,CREDS
    target=STATE
    if target.exists():raise RuntimeError("Existing local enrollment; refusing to overwrite it.")
    if args.imap_port==args.smtp_port:raise ValueError("IMAP and SMTP ports must differ.")
    c={"host":HOST,"tls":"STARTTLS","imap_port":args.imap_port,"smtp_port":args.smtp_port}
    validate_listeners(c)
    if not sys.stdin.isatty():raise RuntimeError("Interactive terminal required for credential enrollment.")
    with warnings.catch_warnings():
        warnings.simplefilter("error",getpass.GetPassWarning)
        iu=input("IMAP username from Bridge mailbox details: ").strip()
        ip=getpass.getpass("IMAP Bridge-generated password (not account password): ")
        su=input("SMTP username (Enter to use IMAP username): ").strip() or iu
        same=input("Use the same Bridge password for SMTP? [Y/n]: ").strip().casefold()
        sp=getpass.getpass("SMTP Bridge-generated password: ") if same in ("n","no") else ip
    if "@" not in iu or "@" not in su or not ip or not sp:raise ValueError("Missing or invalid Bridge mailbox credentials.")
    encrypted=protect_credentials({"imap":{"username":iu,"password":ip},"smtp":{"username":su,"password":sp}})
    del ip,sp
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.parent/(target.name+"-enrollment-"+uuid.uuid4().hex)
    temporary.mkdir()
    old=(STATE,CONFIG,CREDS)
    try:
        STATE=temporary;CONFIG=temporary/"connection.json";CREDS=temporary/"credentials.dpapi"
        CREDS.write_bytes(encrypted)
        CONFIG.write_text(json.dumps(c),encoding="utf-8")
        enroll()
        status()
        if target.exists():raise RuntimeError("State appeared during setup; refusing to overwrite.")
        # On Windows os.rename fails if the destination already exists.
        os.rename(temporary,target)
        print("Setup complete. Verified both logins without reading or sending messages.")
    finally:
        STATE,CONFIG,CREDS=old
        if temporary.exists():
            print("An incomplete encrypted enrollment remains locally; inspect before retrying. Existing state was not replaced.",file=sys.stderr)

def config():
    c=json.loads(CONFIG.read_text())
    if c["host"]!=HOST or c["tls"]!="STARTTLS" or any(not isinstance(c[k],int) or not 1<=c[k]<=65535 for k in ("imap_port","smtp_port")):
        raise RuntimeError("Refusing non-loopback or non-STARTTLS settings.")
    return c

def validate_listeners(c):
    # No secrets in subprocess arguments. Confirm owner, signature and loopback location before enrollment.
    ps=f"""$ErrorActionPreference='Stop';$p=Get-Process bridge | Select-Object -First 1;if(-not $p){{exit 1}}
$s=Get-AuthenticodeSignature -LiteralPath $p.Path;if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'CN=Proton AG'){{exit 2}}
foreach($port in {c['imap_port']},{c['smtp_port']}){{$l=@(Get-NetTCPConnection -State Listen -LocalPort $port);if($l.Count -ne 1 -or $l[0].LocalAddress -ne '127.0.0.1' -or $l[0].OwningProcess -ne $p.Id){{exit 3}}}}"""
    subprocess.run([os.environ.get("PROTON_BRIDGE_ADAPTER_PWSH", "pwsh.exe"),"-NoProfile","-NonInteractive","-Command",ps],check=True,capture_output=True,timeout=30)

def negotiate(proto,c,context):
    if proto=="imap":
        client=imaplib.IMAP4(HOST,c["imap_port"],timeout=15)
        client.starttls(context)
    else:
        client=smtplib.SMTP(HOST,c["smtp_port"],timeout=15)
        client.ehlo();client.starttls(context=context);client.ehlo()
    return client

def peer(client):return client.sock.getpeercert(binary_form=True)

def close(client,proto):
    try:client.logout() if proto=="imap" else client.quit()
    except Exception:
        try:client.shutdown() if proto=="imap" else client.close()
        except Exception:pass

def enroll():
    c=config();validate_listeners(c)
    # First-use certificate discovery ONLY from the verified local signed process.
    # No credentials, mail queries or message submission are sent in this phase.
    if any((STATE/f"{p}.pem").exists() for p in ("imap","smtp")):raise RuntimeError("Certificate enrollment already exists; do not silently replace pins.")
    pairs={}
    for proto in ("imap","smtp"):
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname=False;context.verify_mode=ssl.CERT_NONE
        client=negotiate(proto,c,context)
        try:
            der=peer(client)
            if not der:raise RuntimeError("Bridge did not present a TLS certificate.")
            pairs[proto]=ssl.DER_cert_to_PEM_cert(der)
        finally:close(client,proto)
    validate_listeners(c)
    for proto,pem in pairs.items():
        (STATE/f"{proto}.pem").write_text(pem,encoding="ascii")
    print(json.dumps({"certificate_enrollment":"verified local signed listener; no authentication sent","protocols":list(pairs)}))

def connect(proto):
    c=config();pem=(STATE/f"{proto}.pem").read_text("ascii")
    expected=hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).digest()
    # Trust only the enrolled Bridge certificate. The explicit exact DER pin
    # identifies this loopback endpoint independently of its self-signed DNS name.
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);ctx.check_hostname=False
    ctx.verify_mode=ssl.CERT_REQUIRED;ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cadata=pem)
    client=negotiate(proto,c,ctx)
    try:
        if hashlib.sha256(peer(client)).digest()!=expected:raise RuntimeError("Bridge certificate pin changed; stop and verify via Bridge before re-enrollment.")
        secret=credentials()[proto]
        if proto=="imap":client.login(secret["username"],secret["password"])
        else:client.login(secret["username"],secret["password"])
        return client
    except Exception:close(client,proto);raise

def status():
    result={}
    for proto in ("imap","smtp"):
        client=connect(proto)
        try:
            code,_=client.noop()
            if (proto=="imap" and code!="OK") or (proto=="smtp" and code!=250):raise RuntimeError("Authenticated no-op was not acknowledged.")
            result[proto]={"authenticated":True,"tls":client.sock.version(),"certificate_pin_verified":True,"mail_sent":False}
        finally:close(client,proto)
    print(json.dumps(result))

def q(s):
    if not s or len(s)>250 or any(ord(x)<32 or ord(x)>126 for x in s):raise ValueError("Provide a bounded ASCII mailbox or search string.")
    return '"'+s.replace("\\","\\\\").replace('"','\\"')+'"'

def select_ro(client,folder):
    code,_=client.select(q(folder),readonly=True)
    if code!="OK":raise RuntimeError("Read-only mailbox selection failed.")

def folders():
    c=connect("imap")
    try:
        code,rows=c.list()
        if code!="OK":raise RuntimeError("Mailbox list failed.")
        print(json.dumps({"mailboxes":[r.decode("utf-8","replace") for r in rows if isinstance(r,bytes)]},ensure_ascii=False))
    finally:close(c,"imap")

def header_data(raw,uid):
    m=email.message_from_bytes(raw,policy=policy.default)
    return {"uid":uid,"from":str(m.get("From","")),"to":str(m.get("To","")),"subject":str(m.get("Subject","")),"date":str(m.get("Date",""))}

def search(args):
    keys=[]
    for name,val in (("FROM",args.sender),("SUBJECT",args.subject)):
        if val:keys += [name,q(val)]
    if args.since:
        d=datetime.date.fromisoformat(args.since);keys += ["SINCE",d.strftime("%d-%b-%Y")]
    if not keys:raise ValueError("Specify sender, subject or since date; no unbounded search.")
    c=connect("imap")
    try:
        select_ro(c,args.mailbox)
        code,rows=c.uid("SEARCH",None,*keys)
        if code!="OK":raise RuntimeError("Search failed.")
        uids=rows[0].split()[-args.limit:][::-1];out=[]
        for uid in uids:
            code,data=c.uid("FETCH",uid,"(BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
            if code=="OK":
                out.extend(header_data(x[1],uid.decode()) for x in data if isinstance(x,tuple))
        print(json.dumps({"mailbox":args.mailbox,"matches_returned":len(out),"messages":out},ensure_ascii=False))
    finally:close(c,"imap")

def read(args):
    c=connect("imap")
    try:
        select_ro(c,args.mailbox)
        code,rows=c.uid("FETCH",str(args.uid),"(RFC822.SIZE)")
        size=next((int(m.group(1)) for x in rows if isinstance(x,bytes) for m in [re.search(rb"RFC822.SIZE (\d+)",x)] if m),None)
        if code!="OK" or size is None or size>2_000_000:raise RuntimeError("UID unavailable or message exceeds 2 MB; use the official Mail interface for larger messages.")
        code,rows=c.uid("FETCH",str(args.uid),"(BODY.PEEK[])")
        if code!="OK":raise RuntimeError("Read failed.")
        raw=next((x[1] for x in rows if isinstance(x,tuple)),None)
        if raw is None:raise RuntimeError("Requested UID missing.")
        m=email.message_from_bytes(raw,policy=policy.default)
        body=m.get_body(preferencelist=("plain",))
        result=header_data(raw,str(args.uid))
        result["plain_text"]=(body.get_content() if body else "[No plain-text body; use official Mail UI]")[:args.max_chars]
        print(json.dumps(result,ensure_ascii=False))
    finally:close(c,"imap")

def send_approved(args):
    # Caller must already have the user's approval of this exact draft and recipient set.
    content=Path(args.draft).read_bytes()
    if not hmac.compare_digest(hashlib.sha256(content).hexdigest(),args.approved_sha256.lower()):raise ValueError("Draft differs from the reviewed artifact.")
    draft=json.loads(content)
    if set(draft)!={"to","subject","body"} or not isinstance(draft["to"],list) or not draft["to"]:raise ValueError("Draft must contain only to, subject, body.")
    approved=sorted(args.confirm_to,key=str.casefold);requested=sorted(draft["to"],key=str.casefold)
    if approved!=requested or args.confirm_subject!=draft["subject"]:raise ValueError("Approved recipients/subject do not match draft.")
    if any(not isinstance(a,str) or not re.fullmatch(r"[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+",a) for a in requested):raise ValueError("Invalid recipient.")
    if any("\r" in draft[k] or "\n" in draft[k] for k in ("subject",)):raise ValueError("Invalid subject.")
    sender=credentials()["smtp"]["username"]
    msg=EmailMessage();msg["From"]=sender;msg["To"]=", ".join(requested);msg["Subject"]=draft["subject"];msg.set_content(draft["body"])
    c=connect("smtp")
    try:
        refused=c.send_message(msg,from_addr=sender,to_addrs=requested)
        if refused:raise RuntimeError("SMTP refused one or more recipients; delivery may be partial. Do not retry blindly.")
        print(json.dumps({"smtp_accepted":True,"recipients":len(requested),"delivery_confirmed":False}))
    finally:close(c,"smtp")

def bounded_int(low,high):
    def parse(value):
        number=int(value)
        if not low<=number<=high:raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return number
    return parse

def main():
    p=argparse.ArgumentParser(description="Local Proton Bridge; TLS pin and Windows user-encrypted credentials.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("enroll-certificates");sub.add_parser("status");sub.add_parser("folders")
    st=sub.add_parser("setup");st.add_argument("--imap-port",type=bounded_int(1,65535),required=True);st.add_argument("--smtp-port",type=bounded_int(1,65535),required=True)
    s=sub.add_parser("search");s.add_argument("--mailbox",default="INBOX");s.add_argument("--sender");s.add_argument("--subject");s.add_argument("--since");s.add_argument("--limit",type=bounded_int(1,50),default=10)
    r=sub.add_parser("read");r.add_argument("--mailbox",default="INBOX");r.add_argument("--uid",type=bounded_int(1,4294967295),required=True);r.add_argument("--max-chars",type=bounded_int(100,20000),default=12000)
    a=sub.add_parser("send-approved");a.add_argument("--draft",required=True);a.add_argument("--confirm-to",action="append",required=True);a.add_argument("--confirm-subject",required=True);a.add_argument("--approved-sha256",required=True)
    args=p.parse_args()
    if args.cmd=="setup":setup(args)
    elif args.cmd=="enroll-certificates":enroll()
    elif args.cmd=="status":status()
    elif args.cmd=="folders":folders()
    elif args.cmd=="search":search(args)
    elif args.cmd=="read":read(args)
    elif args.cmd=="send-approved":send_approved(args)

if __name__=="__main__":
    try:main()
    except Exception as e:
        # Avoid dumping authentication messages, mail content, or raw credentials.
        print(json.dumps({"ok":False,"error_type":type(e).__name__,"detail":"Operation stopped; verify Bridge running, local certificate and exact requested scope. Do not retry a potentially committed send."}),file=sys.stderr);sys.exit(1)
