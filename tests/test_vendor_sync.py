
import hashlib,io,json,os,shutil,subprocess,sys,tempfile,threading,unittest
from contextlib import nullcontext,redirect_stderr,redirect_stdout
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT / "src"))
from skill_roots import load  # noqa: E402
sync=load("vendor_sync_test",ROOT / "integrations/vendor_sync.py")
URL="https://github.com/example/repo"
LK="sources.lock.json"
RM="README.md"
MIT="Permission is hereby granted, free of charge.\n"
APACHE="Apache License\nVersion 2.0\n"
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
def gens(root):
  d=root/".tkstack/cache/upstreams"
  return sum(n.startswith("generation-") for n in (os.listdir(d) if d.is_dir() else ()))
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
    "evaluation":"f","files":sync.file_records(vendor)}
    (self.c / LK).write_text(json.dumps({"version":1,"sources":{"example":entry}},indent=2) + "\n")
  def go(self,*args):
    stdout,stderr=io.StringIO(),io.StringIO()
    with patch.object(sync,"tool_root",lambda:self.c),redirect_stdout(stdout),redirect_stderr(stderr):
      code=sync.main(list(args))
    return code,stdout.getvalue(),stderr.getvalue()
  def entry(self):
    return json.loads((self.c / LK).read_text())["sources"]["example"]
  def pin(self,extra=False,text=MIT,name="MIT"):
    self.put(RM,"first\n")
    self.put("package.json",'{"version":"1.0.0"}\n')
    self.put("LICENSE",text)
    if extra:
      self.put("extra.txt","z\n")
      self.put("bin/run","x\n",0o755)
      (self.u / "docs").mkdir()
      (self.u / "docs/link").symlink_to("../README.md")
    revision=self.commit("first")
    self.seed(revision,name)
    return revision
  def v(self,rel):
    return self.c / "vendor/example" / rel
  def same(self,before):
    self.assertEq((tracked(self.c),gens(self.c)),(before,0))
  def manifest(self,name,rel,text):
    path=self.work / name / rel
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text)
    return path.parents[rel.count("/")]
  def assertEq(self,left,right,msg=None):
    self.assertEqual(left,right,msg)
  def test_sync_updates_files(self):
    self.pin(True)
    self.put(RM,"second\n")
    (self.u / "extra.txt").unlink()
    self.put("package.json",'{"version":"1.1.0"}\n')
    self.put("skip.txt","no\n")
    rev=self.commit("second")
    code,_o,err=self.go(*SRC)
    e=self.entry()
    f=e["files"]
    self.assertEq((code,"WARNING" in err,e["revision"],e["version"],e["license"],e["evaluation"],list(e)[-2:],gens(self.c)),
    (0,False,rev,"1.1.0","MIT","f",["evaluation","files"],0),err)
    self.assertFalse(any(n in f or self.v(n).exists() for n in ("extra.txt","skip.txt")))
    self.assertEq(self.v(RM).read_text(),"second\n")
    self.assertEq(f[RM],{"git_blob":blob(b"second\n"),"mode":"100644"})
    self.assertEq((f["bin/run"]["mode"],self.v("bin/run").stat().st_mode&0o111),("100755",0o111))
    self.assertEq((f["docs/link"]["mode"],f["docs/link"]["git_blob"],os.readlink(self.v("docs/link"))),
    ("120000",blob(b"../README.md"),"../README.md"))
  def test_check_dry_run(self):
    first=self.pin()
    self.put(RM,"two\n")
    second=self.commit("second")
    before=tracked(self.c)
    path=self.c / LK
    code,out,err=self.go("--check")
    self.assertEq((code,f"DRIFT example lock={first} upstream={second}" in out,(self.c / ".tkstack").exists()),(1,True,False),err)
    self.same(before)
    saved=path.read_text()
    path.write_text(saved.replace(first,second))
    code,out,_e=self.go("--check")
    self.assertEq((code,out.strip(),(self.c / ".tkstack").exists()),(0,"ok",False))
    path.write_text(saved)
    code,out,err=self.go("--dry-run",*SRC)
    self.assertEq((code,f"dry-run example {first} {second}" in out,(self.c / ".tkstack/locks").exists(),gens(self.c)),(0,True,False,0),err)
    self.same(before)
  def test_faults(self):
    self.pin(True)
    self.put(RM,"changed\n")
    (self.u / "extra.txt").unlink()
    self.commit("second")
    before=tracked(self.c)
    original=(self.c / LK).read_bytes()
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
    raw=(self.c / LK).read_bytes()
    backup=next(self.c.glob("vendor-sync-backup-*")) / "previous/example"
    kept=(backup / RM).read_text() + (backup / "extra.txt").read_text()
    got=json.loads(raw)["sources"]["example"]["files"][RM]["git_blob"]
    self.assertEq((code,"backups remain" in err,raw.endswith(b"\n"),raw != original,kept),(1,True,True,True,"first\nz\n"))
    self.assertEq((got,self.v(RM).read_text(),self.v("extra.txt").exists()),(blob(b"changed\n"),"changed\n",False))
  def test_one_writer(self):
    self.pin()
    self.put(RM,"two\n")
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
    readme,link=root / RM,root / "docs/link"
    readme.write_text("BAD\n")
    link.unlink()
    link.write_text("x\n")
    current=self.c / ".tkstack/cache/upstreams/current"
    current.symlink_to(os.path.relpath(generation,current.parent))
    reused=latest.prepare_sources(self.c)
    code,_o,err=self.go(*SRC)
    self.assertEq((reused.resolve(),readme.read_text(),link.is_symlink(),gens(self.c)),(generation.resolve(),"BAD\n",False,1))
    self.assertEq((code,self.v(RM).read_text(),os.readlink(self.v("docs/link"))),(0,"first\n","../README.md"),err)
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
    self.assertEq(self.entry()["license"],"MIT")
    self.assertTrue(edit(take=True).startswith("unrecognized:"))
    body=(MIT + "a" *70000).encode()
    self.assertEq(edit(body,True),"MIT")
    old=self.v("LICENSE").read_bytes()
    nxt=body[:-1]+b"b"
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
      with self.subTest(rel=rel):
        trees=[self.manifest(f"{label}{i}",rel,fmt.format(v=value))for label,value in (("o","1"),("n","2"))]
        entry={"version":recorded.format(v="1")}
        self.assertIsNone(sync.refresh_version("demo",entry,*trees))
        self.assertEq(entry["version"],recorded.format(v="2"))
    with self.subTest("kept"):
      entry={"version":"9.9.9"}
      warning=sync.refresh_version("demo",entry,self.work / "o0",self.work / "n0")
      self.assertEq((entry["version"],"9.9.9" in warning),("9.9.9",True))
    import re,yaml
    with self.subTest("dependabot"):
      dep=yaml.safe_load((ROOT/".github/dependabot.yml").read_text())
      self.assertEq(dep["version"],2)
      pip=("skills/learn/skills/flowify/templates/maf","skills/learn/skills/reusify/examples/copier")
      npm=("skills/learn/skills/evalify/requirements","skills/learn/skills/lintify/templates/eslint")
      rows={(u["package-ecosystem"],u["directory"]):u for u in dep["updates"]}
      self.assertEq(set(rows),{("github-actions","/"),*(("npm","/"+n) for n in npm),*(("pip","/"+n) for n in pip)})
      for (eco,directory),item in rows.items():
        self.assertEq(item["schedule"]["interval"],"weekly")
        self.assertTrue(item["groups"])
        folder=ROOT/directory.lstrip("/")
        pattern={"pip":"requirements.txt","npm":"package.json","github-actions":".github/workflows/*.yml"}[eco]
        self.assertTrue(any(f.is_file() for f in folder.glob(pattern)),directory)
      hit=rows[("npm","/"+npm[1])]["ignore"]
      self.assertTrue(any(row.get("dependency-name")=="eslint" and "version-update:semver-major" in row.get("update-types",[]) for row in hit))
    flow=(ROOT/".github/workflows/vendor-sync.yml").read_text()
    parsed=yaml.safe_load(flow)
    runs=[step for step in parsed["jobs"]["sync"]["steps"] if "run" in step]
    with self.subTest("vendor-sync"):
      self.assertEq(list(parsed["jobs"]),["sync"])
      self.assertEq(parsed["permissions"],{"actions":"write","contents":"write","pull-requests":"write"})
      self.assertEq(parsed["jobs"]["sync"]["timeout-minutes"],15)
      self.assertIs(parsed["jobs"]["sync"]["steps"][0]["with"]["persist-credentials"],False)
      self.assertNotIn("uses: ./.github/workflows/skills.yml",flow)
      for marker in ('cron: "17 6 * * 1"',"workflow_dispatch:","--require-hashes","--draft","uv_pin=","integrations/uv-requirements.txt","grep -c"):
        self.assertIn(marker,flow)
      self.assertNotRegex(flow,r"uv \d+\.\d+\.\d+")
    with self.subTest("credentials"):
      blanked=0
      for step in runs:
        self.assertNotIn("${{",step["run"])
        lines=[line.strip() for line in step["run"].splitlines()]
        untrusted=any(line.startswith(("python3 integrations/vendor_sync.py","python3 integrations/refresh_locks.py")) or ("uv-requirements.txt" in line and "pip install" in line) for line in lines)
        if untrusted:
          blanked+=1
          self.assertEq(step["env"].get("GH_TOKEN"),"")
          self.assertEq(step["env"].get("GITHUB_TOKEN"),"")
      self.assertEq(blanked,2)
    with self.subTest("publish"):
      publish,=[step for step in runs if "gh pr create" in step["run"]]
      self.assertEq(publish["env"]["GH_TOKEN"],"${{ github.token }}")
      run=publish["run"]
      self.assertIn("printf 'x-access-token:%s' \"$GH_TOKEN\" | base64 -w0",run)
      self.assertIn('hdr="AUTHORIZATION: basic ${basic}"',run)
      self.assertNotIn("bearer",run)
      self.assertIn('echo "::add-mask::$basic"',run)
      for key,n in (("echo ",1),("http.extraheader=$hdr",4),("ls-remote",2),(" push ",2)):
        self.assertEq(run.count(key),n)
      dispatched=run.rindex("gh workflow run skills.yml --ref automation/vendor-sync")
      self.assertLess(run.rindex("git rev-parse HEAD"),dispatched)
      self.assertLess(dispatched,run.rindex("ls-remote --heads origin automation/vendor-sync"))
      notice="REVIEW a\ndetail\nREVIEW b"
      (self.work/"lock-notes.txt").write_text("漢"*70000+"\n"+notice)
      stub="""set -eu
gh(){
  if [[ $2 == list ]]; then
    [[ $* == 'pr list --state open --base trunk --head automation/vendor-sync '* ]] || return 2
    [[ $PR != fail ]] || return 3
    printf %s "$PR"
  else
    echo "$2 $3 $4"
  fi
}
"""
      for value,out in [("","create --base trunk"),("42 true","edit 42 --title"),("42 false","edit 42 --title\nready 42 --undo"),("fail","")]:
        result=subprocess.run(["bash"],input=stub+run[run.index("uv_count="):run.index("expected=")],cwd=ROOT,
          env=dict(PATH=os.environ["PATH"],RUNNER_TEMP=self.work,DEFAULT_BRANCH="trunk",RUN_URL="url",PR=value),text=True,capture_output=True,timeout=10)
        self.assertEq((result.returncode,result.stdout.strip()),(3 if value=="fail" else 0,out))
      body=(self.work/"pr-body.md").read_text()
      self.assertIn(notice,body)
      self.assertLess(len(body.encode()),65536)
      self.assertEq(body.count("漢"),12000-len(notice))
    with self.subTest("skills"):
      skills=(ROOT/".github/workflows/skills.yml").read_text()
      parsed=yaml.safe_load(skills)
      self.assertNotIn("workflow_call",skills)
      self.assertIn("workflow_dispatch",parsed[True])
      checkout=next(step for step in parsed["jobs"]["verify"]["steps"] if "checkout" in step.get("uses",""))
      self.assertIs(checkout["with"]["persist-credentials"],False)
      for step in parsed["jobs"]["verify"]["steps"]:
        self.assertNotIn("${{",step.get("run") or "")
      self.assertIn("sha256sum --check",skills)
      self.assertRegex(skills,r"\b[0-9a-f]{64}\b")
    with self.subTest("action pins"):
      for path in (ROOT/".github/workflows").glob("*.yml"):
        for uses in re.findall(r"(?m)^\s*uses:\s*(\S+)",path.read_text()):
          local=uses.startswith("./") and ".." not in uses
          self.assertTrue(local or re.fullmatch(r".+@[0-9a-f]{40}",uses),uses)
    with self.subTest("outdated pin"):
      root=self.work/"pins"
      rel="req/requirements.lock"
      src=root/"req/requirements.in"
      src.parent.mkdir(parents=True)
      cmd="uv pip compile --generate-hashes --output-file req/requirements.lock req/requirements.in"
      src.write_text("demo==1.0.0\n")
      (root/rel).write_text("# This file was autogenerated by uv via the following command:\n#    "+cmd+"\ndemo==1.0.0 \\\n    --hash=sha256:"+"00"*32+"\ntrans==8.0.0 \\\n    --hash=sha256:"+"11"*32+"\n")
      seen=[]
      def run(argv,cwd):
        seen.append(list(argv))
        args=argv[3:]
        out=args[args.index("--output-file")+1]
        srcp=Path(cwd)/[a for a in args if not a.startswith("-")][-1]
        raw=srcp.read_text()
        name,ver=(raw.split("==",1)+["0"])[:2]
        name=name.split("#",1)[0].strip()
        ver="2.0.0" if "--upgrade" in argv else ver.split()[0]
        extra="" if "--upgrade" not in argv else "trans==9.0.0 \\\n    --hash=sha256:"+"cd"*32+"\n"
        dest=Path(out if Path(out).is_absolute() else Path(cwd)/out)
        dest.write_text(name+"=="+ver+" \\\n    --hash=sha256:"+"ab"*32+"\n"+extra)
      locks=load("refresh_locks_test",ROOT/"integrations/refresh_locks.py")
      self.assertEq(locks.split_compile(["uv","pip","compile","--emit-index-url","in.txt","-o","out.lock"]),(["in.txt"],"out.lock"))
      notes=locks.refresh(root,run=run,locks=(rel,))
      self.assertEq(src.read_text(),"demo==2.0.0\n")
      got=(root/rel).read_text()
      self.assertIn("demo==2.0.0",got)
      self.assertIn("trans==9.0.0",got)
      self.assertNotIn("trans==8.0.0",got)
      self.assertNotIn("trans==",src.read_text())
      self.assertEqual(seen[-1],["uv","pip","compile","--upgrade",*cmd.split()[3:]])
      self.assertIn("--upgrade",seen[0])
      self.assertEqual(len(seen),2)
      self.assertIn("advanced req/requirements.in demo 1.0.0 -> 2.0.0",notes)
