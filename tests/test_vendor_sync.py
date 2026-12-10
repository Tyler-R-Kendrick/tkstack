
import hashlib,io,json,os,shutil,subprocess,sys,tempfile,threading,unittest
from contextlib import nullcontext,redirect_stderr,redirect_stdout
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT / "src"))
from skill_roots import load  # noqa: E402
sync=load("vendor_sync_test",ROOT / "integrations/vendor_sync.py")
URL="https://github.com/example/repo"
MIT="Permission is hereby granted, free of charge.\n"
APACHE="Apache License\nVersion 2.0, January 2004\n"
SRC=("--source","example")
ACCEPT=(*SRC,"--accept-license-change","example")
BUSY="Another dotfiles update"
NOTHING=nullcontext()
def hold(root,ready,done):
  with sync.latest_module().update_lock(root):
    ready.set()
    done.wait(5)
def blob(data):
  return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
def tracked(root):
  found={}
  for path in root.rglob("*"):
    rel=path.relative_to(root).as_posix()
    if rel.startswith((".git",".tkstack"))or "vendor-sync-" in rel:
      continue
    if path.is_symlink():
      found[rel]=("link",os.readlink(path))
    elif path.is_file():
      found[rel]=("file",path.read_bytes(),path.stat().st_mode&0o777)
  return found
class VendorSyncTests(unittest.TestCase):
  def setUp(self):
    self.tmp=tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.work=Path(self.tmp.name)
    self.u,self.c=self.work / "u",self.work / "c"
    self.u.mkdir()
    self.c.mkdir()
    subprocess.run(["git","init","-q","--initial-branch=main",str(self.u)],check=True)
    key="url." + self.u.as_uri() + ".insteadOf"
    env=patch.dict(os.environ,{"GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":key,"GIT_CONFIG_VALUE_0":URL + ".git"})
    env.start()
    self.addCleanup(env.stop)
    sync.FAULT=None
    self.addCleanup(lambda:setattr(sync,"FAULT",None))
  def commit(self,message):
    git=["git","-C",str(self.u)]
    subprocess.run([*git,"add","-A"],check=True)
    subprocess.run([*git,"-c","user.name=A","-c","user.email=a@b.c","commit","-qm",message],check=True)
    return subprocess.check_output([*git,"rev-parse","HEAD"],text=True).strip()
  def put(self,rel,text,mode=0o644):
    path=self.u / rel
    path.parent.mkdir(parents=True,exist_ok=True)
    (path.write_text if isinstance(text,str) else path.write_bytes)(text)
    path.chmod(mode)
  def seed(self,revision,name="MIT"):
    vendor=self.c / "vendor/example"
    shutil.copytree(self.u,vendor,symlinks=True,ignore=shutil.ignore_patterns(".git"))
    entry={"repository":URL,"revision":revision,"path":".","version":"1.0.0","license":name,
    "evaluation":"fixture","files":sync.file_records(vendor)}
    (self.c / "sources.lock.json").write_text(json.dumps({"version":1,"sources":{"example":entry}},indent=2) + "\n")
  def go(self,*args):
    stdout,stderr=io.StringIO(),io.StringIO()
    with patch.object(sync,"tool_root",lambda:self.c),redirect_stdout(stdout),redirect_stderr(stderr):
      code=sync.main(list(args))
    return code,stdout.getvalue(),stderr.getvalue()
  def entry(self):
    return json.loads((self.c / "sources.lock.json").read_text())["sources"]["example"]
  def pin(self,extra=False,text=MIT,name="MIT"):
    self.put("README.md","first\n")
    self.put("package.json",'{"version":"1.0.0"}\n')
    self.put("LICENSE",text)
    if extra:
      self.put("extra.txt","remove me\n")
      self.put("bin/run","#!/bin/sh\necho ok\n",0o755)
      (self.u / "docs").mkdir()
      (self.u / "docs/link").symlink_to("../README.md")
    revision=self.commit("first")
    self.seed(revision,name)
    return revision
  def v(self,rel):
    return self.c / "vendor/example" / rel
  def same(self,before):
    self.assertEqual(tracked(self.c),before)
  def manifest(self,name,rel,text):
    path=self.work / name / rel
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text)
    return path.parents[rel.count("/")]
  def assertEq(self,left,right,msg=None):
    self.assertEqual(left,right,msg)
  def test_sync_updates_files(self):
    self.pin(True)
    self.put("README.md","second\n")
    (self.u / "extra.txt").unlink()
    self.put("package.json",'{"version":"1.1.0"}\n')
    self.put("skip.txt","no\n")
    rev=self.commit("second")
    code,_o,err=self.go(*SRC)
    e=self.entry()
    f=e["files"]
    self.assertEq((code,"WARNING" in err,e["revision"],e["version"],e["license"],e["evaluation"],list(e)[-2:]),
    (0,False,rev,"1.1.0","MIT","fixture",["evaluation","files"]),err)
    self.assertFalse(any(n in f or self.v(n).exists() for n in ("extra.txt","skip.txt")))
    self.assertEq(self.v("README.md").read_text(),"second\n")
    self.assertEq(f["README.md"],{"git_blob":blob(b"second\n"),"mode":"100644"})
    self.assertEq((f["bin/run"]["mode"],self.v("bin/run").stat().st_mode&0o111),("100755",0o111))
    self.assertEq((f["docs/link"]["mode"],f["docs/link"]["git_blob"],os.readlink(self.v("docs/link"))),
    ("120000",blob(b"../README.md"),"../README.md"))
  def test_check_dry_run(self):
    first=self.pin()
    self.put("README.md","two\n")
    second=self.commit("second")
    before=tracked(self.c)
    path=self.c / "sources.lock.json"
    code,out,err=self.go("--check")
    self.assertEq((code,f"DRIFT example lock={first} upstream={second}" in out,(self.c / ".tkstack").exists()),(1,True,False),err)
    self.same(before)
    saved=path.read_text()
    path.write_text(saved.replace(first,second))
    code,out,_e=self.go("--check")
    self.assertEq((code,out.strip(),(self.c / ".tkstack").exists()),(0,"ok",False))
    path.write_text(saved)
    code,out,err=self.go("--dry-run",*SRC)
    self.assertEq((code,f"dry-run example {first} {second}" in out,(self.c / ".tkstack/locks").exists()),(0,True,False),err)
    self.same(before)
  def test_faults(self):
    self.pin(True)
    self.put("README.md","changed\n")
    (self.u / "extra.txt").unlink()
    self.commit("second")
    before=tracked(self.c)
    original=(self.c / "sources.lock.json").read_bytes()
    def run(fault=None,verify=False):
      sync.FAULT=fault
      ctx=patch.object(sync.install_module(),"verify_vendor",side_effect=ValueError("boom")) if verify else NOTHING
      with ctx:
        code,_o,err=self.go(*SRC)
      sync.FAULT=None
      return code,err
    def quiet(needle,fault=None,verify=False):
      code,err=run(fault,verify)
      self.assertEq((code,needle in err,"restore incomplete" in err,any(self.c.glob("vendor-sync-*"))),(1,True,False,False),err)
      self.same(before)
    quiet("boom",verify=True)
    quiet("rename-vendor","rename-vendor")
    quiet("rename-staged","rename-staged")
    code,err=run("lock-restore",True)
    raw=(self.c / "sources.lock.json").read_bytes()
    backup=next(self.c.glob("vendor-sync-backup-*")) / "previous/example"
    kept=(backup / "README.md").read_text() + (backup / "extra.txt").read_text()
    got=json.loads(raw)["sources"]["example"]["files"]["README.md"]["git_blob"]
    self.assertEq((code,"backups remain" in err,raw.endswith(b"\n"),raw != original,kept),(1,True,True,True,"first\nremove me\n"))
    self.assertEq((got,self.v("README.md").read_text(),self.v("extra.txt").exists()),(blob(b"changed\n"),"changed\n",False))
  def test_one_writer(self):
    self.pin()
    self.put("README.md","two\n")
    second=self.commit("second")
    before=tracked(self.c)
    held,release=threading.Event(),threading.Event()
    thread=threading.Thread(target=lambda:hold(self.c,held,release))
    thread.start()
    self.assertTrue(held.wait(5))
    try:
      code,_o,err=self.go(*SRC)
      _c,out,err_c=self.go("--check")
      code2,out2,err2=self.go("--dry-run",*SRC)
      self.assertEq((code,BUSY in err,"DRIFT example" in out,BUSY in err_c,code2,second in out2,BUSY in err2),
      (1,True,True,False,0,True,False),err2)
      self.same(before)
      self.assertTrue((self.c / ".tkstack/locks/dotfiles-update.lock").is_dir())
    finally:
      release.set()
      thread.join(5)
  def test_cache_poison(self):
    self.pin(True)
    latest=sync.latest_module()
    generation=latest.prepare_sources(self.c)
    root=generation / "sources/example"
    readme,link=root / "README.md",root / "docs/link"
    readme.write_text("CORRUPT\n")
    link.unlink()
    link.write_text("not-a-link\n")
    current=self.c / ".tkstack/cache/upstreams/current"
    current.symlink_to(os.path.relpath(generation,current.parent))
    reused=latest.prepare_sources(self.c)
    code,_o,err=self.go(*SRC)
    self.assertEq((reused.resolve(),readme.read_text(),link.is_symlink()),(generation.resolve(),"CORRUPT\n",False))
    self.assertEq((code,self.v("README.md").read_text(),os.readlink(self.v("docs/link"))),(0,"first\n","../README.md"),err)
  def test_license_bytes(self):
    self.pin(text="A\n",name="custom")
    def edit(text=None,take=False):
      before=tracked(self.c)
      if text is not None:
        self.put("LICENSE",text)
        self.commit("e")
      code,_o,err=self.go(*(ACCEPT if take else SRC))
      if take:
        self.assertEq(code,0,err)
        return self.entry()["license"]
      self.assertEq(code,1,err)
      self.same(before)
      return err
    self.assertIn("unrecognized:",edit("B\n"))
    self.assertTrue(edit(take=True).startswith("unrecognized:"))
    self.assertIn("MIT",edit(MIT))
    self.assertEq(edit(take=True),"MIT")
    self.assertIn("unrecognized:",edit("Z\n"))
    self.assertEqual(self.entry()["license"],"MIT")
    self.assertTrue(edit(take=True).startswith("unrecognized:"))
    body=(MIT + "a" *70000).encode()
    self.assertEq(edit(body,True),"MIT")
    old=self.v("LICENSE").read_bytes()
    nxt=body[: - 1] + b"b"
    edit(nxt)
    self.assertEq(self.v("LICENSE").read_bytes(),old)
    self.assertEq(old[:65536],nxt[:65536])
    err=edit(APACHE)
    self.assertIn("--accept-license-change example",err)
    self.assertIn("Apache-2.0",err)
    self.assertEq(edit(take=True),"Apache-2.0")
    self.assertEq(self.entry()["files"]["LICENSE"]["git_blob"],blob(APACHE.encode()))
  def test_versions(self):
    rows=(
    ("VERSION","{v}\n","{v}"),
    ("pyproject.toml",'[project]\nversion="{v}"\n',"post-{v}-source"),
    ("Cargo.toml",'[package]\nversion="{v}"\n[d]\nversion="9"\n',"{v}-source"),
    ("p/plugin.json",'{{"version":"{v}"}}',"{v}-plugin"),
    ("packages/a/package.json",'{{"version":"{v}"}}',"{v}"),
    )
    for i,(rel,fmt,recorded) in enumerate(rows):
      trees=[self.manifest(f"{label}{i}",rel,fmt.format(v=value))for label,value in (("o","1"),("n","2"))]
      entry={"version":recorded.format(v="1")}
      self.assertIsNone(sync.refresh_version("demo",entry,*trees))
      self.assertEq(entry["version"],recorded.format(v="2"))
    entry={"version":"9.9.9"}
    warning=sync.refresh_version("demo",entry,self.work / "o0",self.work / "n0")
    self.assertEq((entry["version"],"9.9.9" in warning),("9.9.9",True))
