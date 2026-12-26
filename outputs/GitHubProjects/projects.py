"""Private ZIP snapshots stored as versioned GitHub release assets."""
from pathlib import Path, PureWindowsPath
import datetime
import fnmatch
import json
import ntpath
import os
import queue
import re
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import threading
import time
import uuid
import zipfile
import webbrowser
from urllib.parse import urlsplit
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ct

BASE = Path(__file__).resolve().parent
DATA = Path.home()/".github-projects"
DATA.mkdir(exist_ok=True)
MAP = DATA/"folders.json"
ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1")
for key in ("GH_TOKEN","GITHUB_TOKEN","GH_HOST","GIT_DIR","GIT_INDEX_FILE","GIT_WORK_TREE"):
    ENV.pop(key,None)
for folder in ("/opt/homebrew/bin","/usr/local/bin",os.path.join(os.getenv("ProgramFiles",""),"GitHub CLI"),os.path.join(os.getenv("LOCALAPPDATA",""),"Microsoft","WinGet","Links"),os.path.join(os.getenv("ProgramFiles",""),"Git","cmd")):
    if Path(folder).is_dir(): ENV["PATH"]=folder+os.pathsep+ENV["PATH"]
SKIP = {".git",".codex",".codex-sync",".github-projects",".ssh",".gnupg",".aws",".azure",".gh","__pycache__","node_modules",".venv",".cache",".terraform"}
PRIVATE = (".env*","*.env","*.pem","*.key","*.pfx","*.p12","*.kdbx","*.jks","id_rsa*","id_ed25519*","*credential*","*password*","*secret*","*token*","auth.json","hosts.yml","config.json.docker",".git-credentials",".netrc",".npmrc",".pypirc")
PREFIX="project-zip-"

def windows_reserved(name):
    checker = getattr(ntpath, "isreserved", None)
    return checker(name) if checker else PureWindowsPath(name).is_reserved()

def require(ok,msg):
    if not ok: raise ValueError(msg)

def run(*args,cwd=None):
    exe=shutil.which(args[0],path=ENV["PATH"])
    require(exe,"Install the missing tool: "+args[0])
    result=sp.run([exe,*map(str,args[1:])],cwd=cwd,env=ENV,stdin=sp.DEVNULL,capture_output=True,timeout=3600,creationflags=getattr(sp,"CREATE_NO_WINDOW",0))
    if result.returncode:
        if args[0]=="gitleaks":raise ValueError("The security scan found a possible secret or could not finish. Nothing was uploaded.")
        raise ValueError(result.stderr.decode(errors="replace").strip()[-1000:] or "Command failed.")
    return result.stdout.decode("utf8").strip()

def api(endpoint):return json.loads(run("gh","api",endpoint))

def records():
    data = json.loads(MAP.read_text(encoding="utf8")) if MAP.exists() else {}
    return {key: {"path": value} if isinstance(value, str) else value for key, value in data.items()}

def folders():
    return {key: entry["path"] for key, entry in records().items()}

def remember(repo, path, operation=None, baseline=None):
    data = records()
    entry = data.setdefault(str(repo["id"]), {})
    path = str(path.resolve())
    if entry.get("path") != path:
        entry.pop("baseline", None)
    entry["path"] = path
    if operation:
        entry[operation] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if baseline is not None:
        entry["baseline"] = baseline
    tmp = MAP.with_name(uuid.uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf8")
    tmp.replace(MAP)

def local_time(value):
    return datetime.datetime.fromisoformat(value).astimezone().strftime("%Y-%m-%d %H:%M:%S") if value else "No recorded transfer"

def chat_url(value):
    value = value.strip()
    url = urlsplit(value)
    require(url.scheme == "https" and url.netloc == "chatgpt.com" and
            re.fullmatch(r"/(?:s|share)/[A-Za-z0-9_-]+", url.path) and not url.query and not url.fragment,
            "Enter a shared ChatGPT link beginning with https://chatgpt.com/s/ or /share/.")
    return value

def clean_links(values):
    require(isinstance(values, list), "Invalid chat link metadata.")
    result=[]
    seen=set()
    for value in values:
        if isinstance(value,str):
            url=chat_url(value)
            name=url
        elif isinstance(value,dict):
            url=chat_url(value.get("url",""))
            name=str(value.get("name","")).strip() or url
        else:
            raise ValueError("Invalid chat link metadata.")
        if url not in seen:
            result.append({"name":name,"url":url})
            seen.add(url)
    return result

def latest_snapshot(repo):
    tags = run("gh","api","--paginate",f"repos/{repo['full_name']}/releases?per_page=100","--jq",
               '.[] | select(.draft == false and (.tag_name | startswith("project-zip-"))) | .tag_name').splitlines()
    return api(f"repos/{repo['full_name']}/releases/tags/{max(tags)}") if tags else None

def release_links(release):
    if not release:
        return []
    match = re.search(r"<!-- project-chat-links\\n(.*?)\\n-->", release.get("body") or "", re.S)
    return clean_links(json.loads(match[1])) if match else []

def chat_notes(body, links):
    body = re.sub(r"<!-- project-chat-links\\n.*?\\n-->", "", body or "", flags=re.S).rstrip()
    return body + "\\n\\n<!-- project-chat-links\\n" + json.dumps(clean_links(links)) + "\\n-->"

def save_release_links(repo, links):
    require(api("user")["login"] == repo["owner"]["login"], "GitHub account changed.")
    personal(repo["owner"]["login"], repo["name"])
    release = latest_snapshot(repo)
    require(release, "Upload a ZIP snapshot first to save chat links with it.")
    merged = clean_links(links + release_links(release))
    with tempfile.TemporaryDirectory() as tmp:
        notes = Path(tmp)/"notes.txt"
        notes.write_text(chat_notes(release.get("body"), merged), encoding="utf8")
        run("gh","release","edit",release["tag_name"],"-R",repo["full_name"],"--notes-file",notes)
    return merged

def skip(path):
    name=path.name.lower()
    return name in SKIP or any(fnmatch.fnmatchcase(name,p) for p in PRIVATE) or path.is_symlink() or getattr(path,"is_junction",lambda:False)()

def signature(path):
    s=path.stat()
    return (s.st_size,s.st_mtime_ns,s.st_ino)

def snapshot(source,temp,report):
    source=source.resolve()
    require(source.is_dir() and source.parent!=source and source!=Path.home() and not temp.resolve().is_relative_to(source) and not any(part.lower() in SKIP for part in source.parts),"Choose a project folder outside application or system data.")
    stage=temp/"contents";stage.mkdir()
    original={}
    def fail(error):raise error
    try:
        for parent,dirs,names in os.walk(source,onerror=fail):
            parent=Path(parent)
            dirs[:]=sorted(d for d in dirs if not skip(parent/d))
            out=stage/parent.relative_to(source);out.mkdir(exist_ok=True)
            for n in sorted(names):
                p=parent/n
                if skip(p):continue
                require(p.is_file(),"Unsupported file: "+n)
                original[p]=signature(p)
                shutil.copy2(p,out/n)
    except PermissionError as exc:
        if sys.platform == "darwin":
            raise ValueError(
                "macOS denied access to this folder:\n"
                f"{exc.filename or source}\n\n"
                "Allow GitHub Projects to access the folder in System Settings > "
                "Privacy & Security > Files and Folders, then quit and reopen the app. "
                "If GitHub Projects is not listed, add it under Full Disk Access."
            ) from exc
        raise ValueError(f"Cannot read this folder or one of its files: {exc.filename or source}") from exc
    report("Scanning snapshot for secrets…",None)
    report_file = temp / "scan-results.json"
    try:
        run("gitleaks","dir","--redact","--no-banner","--ignore-gitleaks-allow","--gitleaks-ignore-path",BASE/"scan.ignore","--config",BASE/"scan.toml","--max-archive-depth","5","--report-path",report_file,stage,cwd=temp)
    except ValueError as exc:
        findings = json.loads(report_file.read_bytes()) if report_file.is_file() else []
        if not findings:
            raise ValueError("Security scan could not finish. Check Gitleaks installation and scan settings.") from exc
        locations = []
        for hit in findings[:10]:
            path = Path(hit["File"])
            if path.is_relative_to(stage):
                path = path.relative_to(stage)
            locations.append(f"{path}:{hit['StartLine']} ({hit['RuleID']})")
        raise ValueError("Upload paused. Review the flagged files:\n" + "\n".join(locations)) from exc
    target=temp/"project.zip"
    report("Compressing project…",0)
    total=sum(v[0] for v in original.values());written=0;last=0
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,allowZip64=True) as archive:
        for folder,dirs,files in os.walk(stage):
            folder=Path(folder)
            if folder!=stage:archive.write(folder,folder.relative_to(stage))
            for n in files:
                p=folder/n
                info=zipfile.ZipInfo.from_file(p,p.relative_to(stage),strict_timestamps=False)
                info.compress_type=zipfile.ZIP_DEFLATED
                with p.open("rb") as src,archive.open(info,"w",force_zip64=True) as dest:
                    while chunk:=src.read(1024*1024):
                        dest.write(chunk);written+=len(chunk)
                        if time.monotonic()-last>.1:
                            report("Compressing project…",written/max(total,1));last=time.monotonic()
    current = {}
    for parent, dirs, names in os.walk(source, onerror=fail):
        parent = Path(parent)
        dirs[:] = [d for d in dirs if not skip(parent/d)]
        for n in names:
            path = parent/n
            if not skip(path):
                current[path] = signature(path)
    require(current == original, "Files changed during capture. Please retry.")
    require(target.stat().st_size<2**31,"Compressed snapshot exceeds the GitHub release asset limit (2 GiB).")
    return target

def restore(archive,parent,name):
    require(re.fullmatch(r"[A-Za-z0-9._-]+",name) and name not in (".",".."),"Invalid project name.")
    dest=parent/(name+"-"+uuid.uuid4().hex[:8])
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage=Path(tmp)/"restore";stage.mkdir()
        with zipfile.ZipFile(archive) as z:
            seen=set()
            for item in z.infolist():
                parts=item.filename.rstrip("/").split("/")
                require(all(s and s not in (".","..") and not windows_reserved(s) and not any(ch in s for ch in '\\:<>|*?"') and not s.endswith((" ",".")) for s in parts),"Unsafe or nonportable archive path.")
                path=stage.joinpath(*parts)
                key=item.filename.rstrip("/").casefold()
                require(key not in seen and not stat.S_ISLNK(item.external_attr>>16),"Duplicate path or archive link.")
                seen.add(key)
                if item.is_dir():path.mkdir(parents=True,exist_ok=True)
                else:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(item) as src,path.open("xb") as out:shutil.copyfileobj(src,out)
        stage.rename(dest)
    return dest

def personal(owner,name):
    r=api(f"repos/{owner}/{name}")
    require(r["private"] and not r["archived"] and r["owner"]["type"]=="User" and r["owner"]["login"]==owner,"Choose an active private repository in your own account.")
    return r

def digest(file):
    import hashlib
    with file.open("rb") as stream:
        return "sha256:"+hashlib.file_digest(stream,"sha256").hexdigest()

def upload(owner,name,source,new,report,links=None):
    require(api("user")["login"]==owner,"GitHub account changed. Refresh first.")
    links = clean_links(links or [])
    if not new:
        existing = personal(owner,name)
        links = clean_links(links + release_links(latest_snapshot(existing)))
    with tempfile.TemporaryDirectory() as tmp:
        file=snapshot(source,Path(tmp),report)
        expected=digest(file)
        full=f"{owner}/{name}"
        if new:run("gh","repo","create",full,"--private","--add-readme")
        repo=personal(owner,name)
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%SZ")
        tag=PREFIX+stamp+"-"+uuid.uuid4().hex[:6]
        report("Uploading ZIP to GitHub…",None)
        notes = Path(tmp)/"notes.txt"
        notes.write_text(chat_notes("ZIP snapshot of the project folder.", links), encoding="utf8")
        run("gh","release","create",tag,str(file),"--repo",full,"--title","Project snapshot · "+stamp,"--notes-file",notes,"--latest=false","--target",repo["default_branch"])
        release=api(f"repos/{full}/releases/tags/{tag}")
        asset=next(a for a in release["assets"] if a["name"]=="project.zip")
        require(asset.get("digest")==expected,"GitHub checksum verification failed.")
        staged = Path(tmp)/"contents"
        baseline = {p.relative_to(staged).as_posix():digest(p) for p in staged.rglob("*") if p.is_file()}
        remember(repo,source,"push",baseline)
        return "Snapshot uploaded and verified."

def remove_path(path):
    require(not path.is_symlink(), f"Refusing to remove a link: {path}")
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()

def merge_snapshot(staged, target, previous, force=False):
    require(target.is_dir() and target.resolve() not in (Path.home(),Path(target.anchor)) and
            not any(part.lower() in SKIP for part in target.resolve().parts),
            "Choose a project folder using Change folder.")
    manifest = {}
    updates = []
    directories = []
    for src in staged.rglob("*"):
        rel = src.relative_to(staged)
        dst = target/rel
        require(not any(skip(target/part) for part in (rel,*rel.parents)) and dst.resolve().is_relative_to(target.resolve()),
                f"Unsafe destination: {rel}")
        if src.is_dir():
            if dst.exists() and not dst.is_dir():
                if force:
                    remove_path(dst)
                else:
                    raise ValueError(f"Folder conflicts with local file: {rel}")
            directories.append(dst)
            continue
        key = rel.as_posix()
        incoming = manifest[key] = digest(src)
        if dst.exists() and not dst.is_file():
            if force:
                remove_path(dst)
            else:
                raise ValueError(f"File conflicts with local folder: {rel}")
        current = digest(dst) if dst.exists() else None
        if current == incoming:
            continue
        if current != previous.get(key):
            if previous.get(key) == incoming:
                continue
            if not force:
                raise ValueError(f"Local and downloaded files differ: {rel}. Back up or reconcile this file before pulling.")
        updates.append((src,dst,current))
    for directory in directories:
        directory.mkdir(parents=True,exist_ok=True)
    for src,dst,original in updates:
        if not force:
            require((digest(dst) if dst.exists() else None)==original, f"File changed during pull: {dst.name}")
        dst.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as out:
            tmp=Path(out.name)
        try:
            shutil.copy2(src,tmp)
            tmp.replace(dst)
        finally:
            tmp.unlink(missing_ok=True)
    return manifest

def receive(owner,repo,parent,report,force=False):
    full=repo["full_name"]
    require(api("user")["login"]==owner and full.startswith(owner+"/"),"GitHub account changed.")
    tags=run("gh","api","--paginate",f"repos/{full}/releases?per_page=100","--jq",'.[] | select(.draft == false and (.tag_name | startswith("project-zip-"))) | .tag_name').splitlines()
    target = parent.resolve()
    require(target.is_dir() and target != Path.home() and target.parent != target and not any(part.lower() in SKIP for part in target.parts),"Choose a dedicated project folder.")
    baseline = None
    if not tags:
        if (target/".git").exists():
            require(Path(run("git","rev-parse","--show-toplevel",cwd=target)).resolve()==target and run("git","remote","get-url","origin",cwd=target) in (repo["clone_url"],repo["ssh_url"]), "This folder belongs to a different repository.")
            require(not run("git","status","--porcelain",cwd=target) and run("git","branch","--show-current",cwd=target)==repo["default_branch"],"Review local changes or select the default branch.")
            run("git","pull","--ff-only","--no-rebase","origin",repo["default_branch"],cwd=target)
        else:
            require(not any(target.iterdir()),"Choose an empty folder for the first Git clone.")
            run("git","clone","--single-branch","--",repo["clone_url"],target)
    else:
        tag=max(tags)
        with tempfile.TemporaryDirectory() as tmp:
            run("gh","release","download",tag,"-R",full,"-p","project.zip","-D",tmp)
            file=Path(tmp)/"project.zip"
            asset=next(a for a in api(f"repos/{full}/releases/tags/{tag}")["assets"] if a["name"]=="project.zip")
            require(asset.get("digest")==digest(file),"Downloaded archive failed checksum verification.")
            report("Restoring files…",None)
            staged=restore(file,Path(tmp),repo["name"])
            entry=records().get(str(repo["id"]),{})
            previous=entry.get("baseline",{}) if entry.get("path")==str(target) else {}
            baseline=merge_snapshot(staged,target,previous,force=force)
    remember(repo,target,"pull",baseline)
    return "Saved to "+str(target)

ct.set_appearance_mode("dark")
BG="#0e1018";CARD="#191c29";ROW="#222637";INK="#f4f4ff";MUTED="#adb1c7";ACC="#baadff"
class Window:
    def __init__(self,root):
        self.root=root;self.queue=queue.Queue();self.busy=False;self.owner="";self.rows=[];self.selected=None;self.controls=[]
        root.configure(fg_color=BG);root.title("GitHub Projects")
        width=max(480,min(1080,root.winfo_screenwidth()-80))
        height=max(380,min(900,root.winfo_screenheight()-30))
        root.geometry(f"{width}x{height}");root.minsize(480,360)
        root.grid_columnconfigure(0,weight=1)
        root.grid_rowconfigure(0,weight=1)
        def label(parent,text,size,**kw):return ct.CTkLabel(parent,text=text,font=("IRANSansX",size,kw.pop("weight","normal")),text_color=kw.pop("color",INK),**kw)
        self.label=label
        self.page=ct.CTkScrollableFrame(root,fg_color=BG,corner_radius=0)
        self.page.grid(row=0,column=0,sticky="nsew")
        root.bind("<Configure>",self.resize_layout,add="+")
        head=ct.CTkFrame(self.page,fg_color="transparent");head.pack(fill="x",padx=24,pady=(14,6))
        self.title_label=label(head,"GitHub Projects",28,weight="bold")
        self.title_label.pack(side="left",anchor="w")
        head_actions=ct.CTkFrame(head,fg_color="transparent");head_actions.pack(side="right")
        self.head_actions=head_actions
        self.button(head_actions,"Account access",self.auth).pack(side="right")
        self.button(head_actions,"Refresh",self.refresh).pack(side="right",padx=(0,8))
        hero=ct.CTkFrame(self.page,fg_color="#302944",corner_radius=26);hero.pack(fill="x",padx=24,pady=6)
        left=ct.CTkFrame(hero,fg_color="transparent");left.pack(side="left",padx=24,pady=20)
        self.hero_left=left;self.hero=hero
        label(left,"Folder snapshots",24,weight="bold").pack(anchor="w")
        self.subtitle=label(left,"Back up a folder as a private ZIP on GitHub.",14,color="#d7d0ed",justify="left")
        self.subtitle.pack(anchor="w")
        self.new_snapshot_button=self.button(hero,"＋  New snapshot",lambda:self.send(True),True)
        self.new_snapshot_button.pack(side="right",padx=18)
        nav=ct.CTkFrame(self.page,fg_color="transparent");nav.pack(fill="x",padx=28,pady=(8,5))
        label(nav,"Repositories",19,weight="bold").pack(side="left")
        self.connection=label(nav,"Connecting…",13,color=MUTED);self.connection.pack(side="right")
        self.search=ct.CTkEntry(self.page,placeholder_text="Search repositories by name…",height=38,corner_radius=16,fg_color=CARD,border_color=ROW,font=("IRANSansX",14))
        self.search.pack(fill="x",padx=24,pady=(0,7))
        self.search.bind("<KeyRelease>",lambda event:self.filter_rows())
        root.bind("<Control-f>",lambda event:self.search.focus_set())
        self.list=ct.CTkScrollableFrame(self.page,fg_color=CARD,corner_radius=20,height=170)
        self.list.pack(fill="x",padx=24,pady=(0,7))
        details=ct.CTkFrame(self.page,fg_color=CARD,corner_radius=17)
        details.pack(fill="x",padx=24,pady=(0,7))
        self.button(details,"Change folder",self.change_folder).pack(anchor="e",padx=12,pady=8)
        self.folder_info=label(details,"",14,anchor="w",wraplength=max(220,width-260),justify="left")
        self.folder_info.pack(fill="x",padx=14,pady=(8,1))
        self.history=label(details,"",12,color=MUTED,anchor="w",justify="left",wraplength=400)
        self.history.pack(fill="x",padx=14,pady=(0,8))
        self.button(details,"Chat links  +",self.show_chats).pack(anchor="w",padx=14,pady=(0,8))
        self.replace_conflicts=ct.BooleanVar(value=False)
        ct.CTkCheckBox(details,text="Replace local conflicts during Download",variable=self.replace_conflicts,
                      corner_radius=8,fg_color=ACC,hover_color="#cabbff",text_color=INK,font=("IRANSansX",12)).pack(anchor="w",padx=14,pady=(0,10))
        foot=ct.CTkFrame(root,fg_color=CARD,corner_radius=22);foot.grid(row=1,column=0,sticky="ew",padx=24,pady=(0,8))
        self.state=label(foot,"Ready",13,color=MUTED,anchor="w",wraplength=max(220,width-60));self.state.pack(fill="x",padx=16,pady=(10,3))
        actions=ct.CTkFrame(foot,fg_color="transparent");actions.pack(fill="x",padx=10,pady=(0,10))
        self.button(actions,"Upload ZIP",lambda:self.send(False),True).pack(side="right",padx=(4,3))
        self.button(actions,"Download",self.download).pack(side="right",padx=3)
        self.progress=ct.CTkProgressBar(root,height=5,corner_radius=3,progress_color=ACC,fg_color="#242333")
        self.progress.grid(row=2,column=0,sticky="ew");self.progress.set(0)
        self.root.after(40,self.poll);self.refresh()
    def resize_layout(self,event):
        if event.widget is not self.root:return
        if not hasattr(self,"state"):return
        width=event.width/self.root._get_window_scaling()
        self.folder_info.configure(wraplength=max(180,width-110))
        self.history.configure(wraplength=max(180,width-110))
        self.subtitle.configure(wraplength=max(180,min(360,width-150)))
        self.state.configure(wraplength=max(180,width-90))
        if width<720:
            self.title_label.pack_configure(side="top",anchor="w")
            self.head_actions.pack_configure(side="top",fill="x",pady=(5,0))
            self.hero_left.pack_configure(side="top",fill="x",padx=20,pady=(14,4))
            self.new_snapshot_button.pack_configure(side="right",padx=18,pady=(0,12))
        else:
            self.title_label.pack_configure(side="left",anchor="w")
            self.head_actions.pack_configure(side="right",fill="none",pady=0)
            self.hero_left.pack_configure(side="left",fill="none",padx=24,pady=20)
            self.new_snapshot_button.pack_configure(side="right",padx=18,pady=0)
    def button(self,parent,text,fn,primary=False):
        b=ct.CTkButton(parent,text=text,command=fn,width=112,height=38,corner_radius=18,font=("IRANSansX",14,"bold"),text_color="#211b35" if primary else INK,fg_color=ACC if primary else ROW,hover_color="#cabbff" if primary else "#353950")
        self.controls.append(b);return b
    def poll(self):
        while not self.queue.empty():self.queue.get()()
        self.root.after(45,self.poll)
    def display(self,msg,value):
        self.state.configure(text=msg);self.progress.stop()
        if value is None:
            self.progress.configure(mode="indeterminate");self.progress.start()
        else:
            self.progress.configure(mode="determinate");self.progress.set(value)
    def report(self,msg,value):self.queue.put(lambda:self.display(msg,value))
    def task(self,msg,fn):
        if self.busy:return
        self.busy=True;self.display(msg,None)
        for b in self.controls:b.configure(state="disabled")
        def worker():
            try:result=fn();error=""
            except Exception as e:result=None;error=str(e)
            def done():
                self.busy=False
                for b in self.controls:b.configure(state="normal")
                self.display(error and "Action failed" or "Ready",0)
                if error:
                    if msg.startswith("Loading repositories"):self.connection.configure(text="Connection unavailable",text_color="#efa8a5")
                    messagebox.showerror("GitHub Projects",error,parent=self.root)
                elif callable(result):result()
                elif isinstance(result,tuple):self.render(*result)
                elif result:self.refresh(result)
            self.queue.put(done)
        threading.Thread(target=worker,daemon=True).start()
    def refresh(self,message="Ready"):
        def fetch():
            owner=api("user")["login"]
            pages=json.loads(run("gh","api","--paginate","--slurp","user/repos?affiliation=owner&per_page=100"))
            return owner,[r for page in pages for r in page if r["owner"]["login"]==owner],message
        self.connection.configure(text="Checking connection…")
        self.task("Loading repositories…",fetch)
    def render(self,owner,rows,message):
        self.owner=owner;self.rows=sorted(rows,key=lambda repo:repo["created_at"],reverse=True)
        self.connection.configure(text=f"●  {owner}    ·    {len(rows)} repositories",text_color="#98d9b2")
        self.state.configure(text=message)
        self.filter_rows()

    def filter_rows(self):
        query = self.search.get().strip().casefold()
        rows = [repo for repo in self.rows if query in repo["name"].casefold()]
        for w in self.list.winfo_children():w.destroy()
        self.tiles={}
        if not rows:
            self.label(self.list,"No matching repositories",14,color=MUTED).pack(pady=18)
        for repo in rows:
            name=repo["name"];path=folders().get(str(repo["id"]))
            row=ct.CTkFrame(self.list,corner_radius=14,fg_color=ROW);row.pack(fill="x",padx=5,pady=3)
            self.tiles[name]=row
            row.grid_columnconfigure(1,weight=1)
            icon=self.label(row,name[:1].upper(),16,weight="bold",width=36,fg_color="#393450",corner_radius=12);icon.grid(row=0,column=0,rowspan=2,padx=12,pady=9)
            title=self.label(row,name,15,weight="bold",anchor="w",justify="left",wraplength=230);title.grid(row=0,column=1,sticky="ew",padx=(0,12),pady=(5,0))
            meta=self.label(row,("Private" if repo["private"] else "Public")+("   ·   Linked" if path else "")+"   ·   Created "+repo["created_at"][:10],12,color=MUTED,anchor="w");meta.grid(row=1,column=1,sticky="ew",padx=(0,12),pady=(0,5))
            for w in (row,icon,title,meta):w.bind("<Button-1>",lambda e,r=repo:self.select(r))
        self.select(next((r for r in rows if self.selected and r["id"]==self.selected["id"]),rows[0] if rows else None))
    def select(self,r):
        self.selected=r
        entry=records().get(str(r["id"]),{}) if r else {}
        self.folder_info.configure(text="Default folder   ·   "+entry.get("path","Not set"))
        self.history.configure(text="Last push   "+local_time(entry.get("push"))+"      |      Last pull   "+local_time(entry.get("pull")))
        for n,t in self.tiles.items():t.configure(fg_color="#403957" if r and r["name"]==n else ROW)
    def change_folder(self):
        if not self.selected:return
        folder=filedialog.askdirectory(title="Choose default project folder",initialdir=folders().get(str(self.selected["id"])))
        if folder:
            remember(self.selected,Path(folder))
            self.filter_rows()

    def send(self,new):
        repo=self.selected
        if not self.owner or (not new and not repo):return
        folder=None if new else folders().get(str(repo["id"]))
        if not folder:folder=filedialog.askdirectory(title="Choose default project folder")
        if not folder:return
        p=Path(folder)
        if new:
            dlg=ct.CTkInputDialog(title="New private repository",text="Repository name",font=("IRANSansX",15),fg_color=CARD,button_fg_color="#675693")
            n=dlg.get_input()
            if not n:return
        else:n=repo["name"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}",n):return messagebox.showerror("Repository name","Use letters, numbers, dots, underscores or hyphens.")
        self.chat_dialog([], lambda links: self.task("Capturing folder…",lambda:upload(self.owner,n,p,new,self.report,links)), "Upload ZIP")
    def download(self):
        r=self.selected
        if r:
            folder=folders().get(str(r["id"])) or filedialog.askdirectory(title="Choose default project folder for pull")
            if folder:
                def download():
                    release = latest_snapshot(r)
                    links = release_links(release)
                    result = receive(self.owner,r,Path(folder),self.report,force=self.replace_conflicts.get())
                    return lambda: self.after_download(result, links, r)
                self.task("Downloading from GitHub…",download)
    def after_download(self, result, links, repo):
        self.refresh(result)
        self.chat_dialog(links, lambda values: self.save_chats(repo, values), "Save links")

    def show_chats(self):
        repo = self.selected
        if not repo:return
        def fetch():
            links = release_links(latest_snapshot(repo))
            return lambda: self.chat_dialog(links, lambda values: self.save_chats(repo, values), "Save links")
        self.task("Loading chat links…", fetch)

    def save_chats(self, repo, links):
        self.task("Saving chat links…", lambda: (save_release_links(repo, links), "Chat links saved.")[1])

    def chat_dialog(self, links, on_save, action):
        values = clean_links(links)
        win = ct.CTkToplevel(self.root)
        win.title("Project chat history")
        win.geometry("710x520")
        win.minsize(420,360)
        win.grid_columnconfigure(0,weight=1)
        win.grid_rowconfigure(2,weight=1)
        win.transient(self.root)
        win.after(150,win.grab_set)
        self.label(win,"Project chat history",22,weight="bold").grid(row=0,column=0,sticky="w",padx=22,pady=(18,4))
        hint=self.label(win,"Add a named shared link with +. Newest links appear first; use ✕ to remove one.",13,color=MUTED,wraplength=360,justify="left")
        hint.grid(row=1,column=0,sticky="ew",padx=22)
        panel=ct.CTkScrollableFrame(win,fg_color=CARD,corner_radius=16)
        panel.grid(row=2,column=0,sticky="nsew",padx=20,pady=12)
        def redraw():
            for child in panel.winfo_children():child.destroy()
            if not values:self.label(panel,"No chat links saved yet.",14,color=MUTED).pack(pady=12)
            for value in values:
                row=ct.CTkFrame(panel,fg_color=ROW,corner_radius=10)
                row.pack(fill="x",pady=4)
                link_button=ct.CTkButton(row,text=value["name"]+"\n"+value["url"],anchor="w",fg_color="transparent",hover_color="#353950",
                    font=("IRANSansX",13),command=lambda link=value:webbrowser.open(link["url"]))
                row.grid_columnconfigure(0,weight=1)
                link_button.grid(row=0,column=0,sticky="ew",padx=(4,0))
                ct.CTkButton(row,text="✕",width=42,fg_color="transparent",hover_color="#7d3c56",
                    command=lambda link=value:remove(link)).grid(row=0,column=1,padx=4)
        def remove(link):
            values[:] = [item for item in values if item["url"] != link["url"]]
            redraw()
        line=ct.CTkFrame(win,fg_color="transparent");line.grid(row=3,column=0,sticky="ew",padx=20)
        line.grid_columnconfigure(0,weight=1)
        name_entry=ct.CTkEntry(line,placeholder_text="Link name",height=38,width=180)
        name_entry.grid(row=0,column=0,columnspan=2,sticky="ew",pady=(0,8))
        entry=ct.CTkEntry(line,placeholder_text="https://chatgpt.com/s/…",height=38)
        entry.grid(row=1,column=0,sticky="ew")
        def add():
            try:
                value=chat_url(entry.get())
            except ValueError as exc:
                messagebox.showerror("Chat link",str(exc),parent=win);return False
            name=name_entry.get().strip() or value
            values[:] = clean_links([{"name":name,"url":value}]+values)
            name_entry.delete(0,"end")
            entry.delete(0,"end");redraw()
            return True
        ct.CTkButton(line,text="+",width=42,height=38,corner_radius=14,command=add).grid(row=1,column=1,padx=(8,0))
        def finish():
            if entry.get().strip() and not add():return
            win.destroy()
            if on_save:on_save(values)
        ct.CTkButton(win,text=action,height=38,corner_radius=16,command=finish).grid(row=4,column=0,sticky="e",padx=20,pady=16)
        redraw()

    def auth(self):
        def authorize():
            try:api("user");active=True
            except ValueError:active=False
            gh=shutil.which("gh",path=ENV["PATH"])
            args=[gh,"auth","refresh","-h","github.com"] if active else [gh,"auth","login","-h","github.com","-p","https","--web"]
            if sys.platform=="darwin":
                import shlex
                # GitHub CLI otherwise uses macOS's default browser/profile. Use the
                # already-running Chrome app so its current Google/GitHub session is
                # reused instead of opening a different browser profile.
                browser = DATA/"open-github-browser"
                browser.write_text('#!/bin/sh\nexec /usr/bin/open -a "Google Chrome" "$1"\n', encoding="utf8")
                browser.chmod(0o700)
                command = f"export GH_BROWSER={shlex.quote(str(browser))}; {shlex.join(args)}"
                sp.run(["osascript","-e",'on run argv\n tell application "Terminal" to do script (item 1 of argv)\nend run',command],check=True)
                return "Finish authorization in Terminal, then refresh."
            env=ENV.copy();env.pop("GH_PROMPT_DISABLED",None)
            sp.run(args,env=env,creationflags=getattr(sp,"CREATE_NEW_CONSOLE",0),check=True)
            return "Account access updated."
        self.task("Waiting for authorization…",authorize)

def main():
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GitHubProjects.Desktop")
    root=ct.CTk()
    icon=BASE/"assets/github-projects-icon.ico"
    if sys.platform=="win32" and icon.exists():
        root.after(250,lambda:root.iconbitmap(str(icon)))
    Window(root);root.mainloop()

if __name__=="__main__":main()
