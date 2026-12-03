#!/usr/bin/env python3
"""Tests of dot-update's store commands and of the store's place in system updates,
against a fake pacman (a scenario in JSON). Root-only commands run under `unshare -r`.

    python3 -I tools/test-dot-update.py
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DOT_UPDATE = os.path.join(HERE, "..", "packages", "dot-update", "dot-update")

FAKE_PACMAN = r'''#!/usr/bin/env python3
import json, os, sys
state_path = os.environ["FAKE_STATE"]
with open(state_path) as f:
    st = json.load(f)
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(" ".join(args) + "\n")
local, sync = st["local"], st["sync"]

def opt(name):
    if name in args:
        return args[args.index(name) + 1]
    return None

def targets():
    return args[args.index("--") + 1:] if "--" in args else []

def outdated(n):
    return n in local and n in sync and sync[n]["version"] != local[n]["version"]

def save():
    with open(state_path, "w") as f:
        json.dump(st, f)

def rs_plan(name):
    """The package and its dependencies that nothing else needs, as pacman -Rs."""
    return [name] + [d for d in local[name].get("requires", [])
                     if local.get(d, {}).get("reason") == "dep"
                     and all(d not in q.get("requires", []) for m, q in local.items() if m != name)]

op = args[0]
if op == "-Qi":
    for n, p in sorted(local.items()):
        req = [m for m, q in local.items() if n in q.get("requires", [])]
        print(f"Name            : {n}")
        print(f"Version         : {p['version']}")
        print(f"Required By     : {'  '.join(sorted(req)) or 'None'}")
        print("Install Reason  : " + ("Explicitly installed" if p.get("reason", "explicit") == "explicit"
                                      else "Installed as a dependency for another package"))
        print()
elif op == "-Q":
    for n in targets() or args[1:]:
        if n in local:
            print(n, local[n]["version"])
        else:
            sys.exit(1)
elif op == "-Qu":
    names = targets() or list(local)
    lines = [f"{n} {local[n]['version']} -> {sync[n]['version']}" for n in names if outdated(n)]
    print("\n".join(lines))
    sys.exit(0 if lines else 1)
elif op == "-Qlq":
    print("\n".join(local.get(targets()[0], {}).get("files", [])))
elif op == "-Ql":
    for n in targets():
        for path in local.get(n, {}).get("files", []):
            print(n, path)
elif op == "-Qoq":
    owners = [n for n, p in local.items() if targets()[0] in p.get("files", [])]
    if not owners:
        print(f"error: No package owns {targets()[0]}", file=sys.stderr); sys.exit(1)
    print(owners[0])
elif op == "-Slq":
    print("\n".join(n for n, p in sync.items() if p.get("repo") == args[1]))
elif op == "-Si":
    for n in args[1:]:
        if n in sync:
            print(f"Name            : {n}\nDescription     : {sync[n].get('desc', n)}\n")
elif op == "-Sy":
    pass
elif op == "-Sup":
    ignore = set((opt("--ignore") or "").split(",")) - {""}
    ups = [n for n in local if outdated(n) and n not in ignore]
    for rule in st.get("breaks", []):           # upgrading `sys` breaks `app` unless it comes too
        if rule["sys"] in ups and rule["app"] in ignore:
            print(f":: installing {rule['sys']} (2) breaks dependency 'lib.so=1-64' required by {rule['app']}", file=sys.stderr)
            sys.exit(1)
    for rule in st.get("needs", []):            # `sys` needs `dep` newer
        if rule["sys"] in ups and rule["dep"] in ignore:
            print(f":: unable to satisfy dependency '{rule['dep']}>=2' required by {rule['sys']}", file=sys.stderr)
            sys.exit(1)
    for n in sorted(ups):
        print(n, sync[n]["version"])
elif op == "-Sp":
    name = targets()[0]
    if name not in sync:
        print(f"error: target not found: {name}"); sys.exit(1)
    plan = [n for n in [name] + sync[name].get("pulls", []) if n not in local or outdated(n)]
    print("\n".join(plan))
elif op == "-Rsp":
    print("\n".join(rs_plan(targets()[0])))
elif op in ("-S", "-Su", "-Rs"):
    print("Packages (1) x")
    print(":: Processing package changes...")
    print("(1/1) installing x")
    if op == "-S":
        name = targets()[0]
        for n in [name] + sync[name].get("pulls", []):
            if n not in local or outdated(n):
                local[n] = {"version": sync[n]["version"], "reason": "explicit" if n == name else "dep",
                            "requires": sync[n].get("requires", []), "files": sync[n].get("files", [])}
    elif op == "-Rs":
        name = targets()[0]
        for d in rs_plan(name):
            local.pop(d, None)
    save()
else:
    print("fake pacman: unknown " + " ".join(args), file=sys.stderr)
    sys.exit(2)
'''


def scenario():
    """app and app2 come from the store; libA is only app's, libB is shared with the
    system package sysx; newapp would pull an upgrade of libB, newapp2 a new libC."""
    local = {
        "sysx": {"version": "1", "reason": "explicit", "requires": ["libB"]},
        "libsys": {"version": "1", "reason": "explicit"},
        "app": {"version": "1", "reason": "explicit", "requires": ["libA", "libB"]},
        "app2": {"version": "1", "reason": "explicit", "requires": ["libA"]},
        "libA": {"version": "1", "reason": "dep"},
        "libB": {"version": "1", "reason": "dep"},
        "manual": {"version": "1", "reason": "explicit"},
    }
    sync = {n: {"version": p["version"], "desc": f"{n} summary"} for n, p in local.items()}
    sync["app"] = {"version": "2", "desc": "App", "pulls": ["libB"]}
    sync["libB"] = {"version": "2", "desc": "B"}
    sync["app2"] = {"version": "2", "desc": "App two", "pulls": ["libA"]}
    sync["libA"] = {"version": "2", "desc": "A"}
    sync["libsys"] = {"version": "2", "desc": "System library"}
    sync["newapp"] = {"version": "1", "desc": "New", "pulls": ["libB"]}
    sync["newapp2"] = {"version": "1", "desc": "New two", "pulls": ["libC"], "requires": ["libC"],
                       "files": ["/usr/bin/newapp2", "/usr/share/applications/org.example.NewApp.desktop",
                                 "/usr/share/applications/org.example.NewApp.Helper.desktop"]}
    local["manual"]["files"] = ["/usr/share/applications/manual.desktop"]
    # Installed by hand too, but with no launcher: a command line tool stays the user's.
    local["tool"] = {"version": "1", "reason": "explicit", "files": ["/usr/bin/tool"]}
    # One of Dot's own, installed by hand later: it stays with the system (Settings).
    local["dot-extra"] = {"version": "1", "reason": "explicit", "files": ["/usr/share/applications/dot-extra.desktop"]}
    sync["libC"] = {"version": "1", "desc": "C"}
    sync["dot-extra"] = {"version": "1", "desc": "Dot extra", "repo": "dot"}
    return {"local": local, "sync": sync}


class DotUpdate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.state = os.path.join(self.tmp, "state.json")
        self.log = os.path.join(self.tmp, "log")
        self.store = os.path.join(self.tmp, "store", "installed")
        self.system = os.path.join(self.tmp, "system-packages")
        with open(self.system, "w") as f:
            f.write("sysx\nlibsys\n")
        self.pacman = os.path.join(self.tmp, "pacman")
        self.apps = os.path.join(self.tmp, "Applications")
        os.makedirs(self.apps)
        # Someone else's link of the same name is left alone.
        os.symlink("/elsewhere/other.desktop", os.path.join(self.apps, "other.desktop"))
        with open(self.pacman, "w") as f:
            f.write(FAKE_PACMAN)
        os.chmod(self.pacman, 0o755)
        self.write(scenario())
        os.makedirs(os.path.dirname(self.store))
        with open(self.store, "w") as f:
            f.write("app\napp2\ngone\n")
        open(self.log, "w").close()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, st):
        with open(self.state, "w") as f:
            json.dump(st, f)

    def read(self):
        with open(self.state) as f:
            return json.load(f)

    def run_cmd(self, *args, root=False):
        env = dict(os.environ, DOT_UPDATE_PACMAN=self.pacman, DOT_UPDATE_STORE_FILE=self.store,
                   DOT_UPDATE_SYSTEM_FILE=self.system,
                   DOT_UPDATE_APPLICATIONS=self.apps,
                   FAKE_STATE=self.state, FAKE_LOG=self.log, LC_ALL="C")
        cmd = (["unshare", "-r"] if root else []) + ["bash", DOT_UPDATE, *args]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        records = [line.split("\t") for line in r.stdout.splitlines() if line]
        return r.returncode, records, r.stderr

    def logged(self, op):
        with open(self.log) as f:
            return [line.split() for line in f if line.startswith(op + " ")]

    def test_store_installed_lists_only_installed_store_apps(self):
        rc, recs, _ = self.run_cmd("store-installed")
        self.assertEqual(rc, 0)
        self.assertEqual(recs, [["app", "app", "1"], ["app", "app2", "1"]])

    def test_store_list_ready_and_waiting(self):
        rc, recs, err = self.run_cmd("store-list")
        self.assertEqual(rc, 0, err)
        states = {r[1]: r[2] for r in recs if r[0] == "state"}
        # app would upgrade libB, which the system package sysx needs too; app2 only libA.
        self.assertEqual(states, {"app": "system", "app2": "ready"})
        self.assertIn(["package", "app2", "2", "App two"], recs)

    def test_list_leaves_the_store_out(self):
        rc, recs, err = self.run_cmd("list")
        self.assertEqual(rc, 0, err)
        names = {r[1] for r in recs if r[0] == "package"}
        # libB is needed by the system (sysx) as well, so it is a system package.
        self.assertEqual(names, {"libsys", "libB"})
        self.assertFalse([r for r in recs if r[0] == "also"])

    def test_list_carries_a_store_app_the_system_would_break(self):
        st = self.read()
        st["breaks"] = [{"sys": "libsys", "app": "app2"}]
        self.write(st)
        rc, recs, err = self.run_cmd("list")
        self.assertEqual(rc, 0, err)
        self.assertIn("app2", {r[1] for r in recs if r[0] == "package"})
        self.assertIn(["also", "app2"], [r[:2] for r in recs])

    def test_list_brings_a_store_dependency_a_system_package_needs(self):
        st = self.read()
        st["needs"] = [{"sys": "libsys", "dep": "libA"}]
        self.write(st)
        rc, recs, err = self.run_cmd("list")
        self.assertEqual(rc, 0, err)
        self.assertIn("libA", {r[1] for r in recs if r[0] == "package"})

    def test_apply_ignores_the_store(self):
        rc, _, err = self.run_cmd("apply", root=True)
        self.assertEqual(rc, 0, err)
        su = self.logged("-Su")
        self.assertEqual(len(su), 1)
        ignored = set(su[0][su[0].index("--ignore") + 1].split(","))
        self.assertEqual(ignored, {"app", "app2", "libA"})
        self.assertEqual(su[0][1:3], ["--noconfirm", "--noprogressbar"])

    def test_apply_does_not_ignore_what_it_would_break(self):
        st = self.read()
        st["breaks"] = [{"sys": "libsys", "app": "app2"}]
        self.write(st)
        rc, _, err = self.run_cmd("apply", root=True)
        self.assertEqual(rc, 0, err)
        su = self.logged("-Su")[0]
        self.assertEqual(set(su[su.index("--ignore") + 1].split(",")), {"app", "libA"})

    def test_store_install_blocked_by_a_system_package(self):
        rc, recs, _ = self.run_cmd("store-install", "newapp", root=True)
        self.assertEqual(rc, 3)
        self.assertIn(["blocked", "libB"], [r[:2] for r in recs])
        self.assertEqual(self.logged("-S"), [])
        with open(self.store) as f:
            self.assertNotIn("newapp", f.read().split())

    def test_store_install_and_remove(self):
        rc, recs, err = self.run_cmd("store-install", "newapp2", root=True)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.logged("-S")[0], ["-S", "--noconfirm", "--noprogressbar", "--needed", "--", "newapp2"])
        with open(self.store) as f:
            self.assertIn("newapp2", f.read().split())
        self.assertEqual(self.read()["local"]["libC"]["reason"], "dep")
        rc, recs, err = self.run_cmd("store-remove", "newapp2", root=True)
        self.assertEqual(rc, 0, err)
        self.assertNotIn("newapp2", self.read()["local"])
        self.assertNotIn("libC", self.read()["local"])
        with open(self.store) as f:
            self.assertNotIn("newapp2", f.read().split())

    def test_store_applications_are_linked_into_applications(self):
        rc, _, err = self.run_cmd("store-install", "newapp2", root=True)
        self.assertEqual(rc, 0, err)
        link = os.path.join(self.apps, "org.example.NewApp.desktop")
        self.assertEqual(os.readlink(link), "/usr/share/applications/org.example.NewApp.desktop")
        self.assertTrue(os.path.islink(os.path.join(self.apps, "org.example.NewApp.Helper.desktop")))
        rc, _, err = self.run_cmd("store-remove", "newapp2", root=True)
        self.assertEqual(rc, 0, err)
        self.assertEqual(sorted(os.listdir(self.apps)), ["other.desktop"])

    def test_an_adopted_application_is_linked_too(self):
        rc, _, err = self.run_cmd("store-install", "manual", root=True)
        self.assertEqual(rc, 0, err)
        self.assertEqual(os.readlink(os.path.join(self.apps, "manual.desktop")), "/usr/share/applications/manual.desktop")

    def test_store_install_of_a_system_package_is_refused(self):
        rc, recs, _ = self.run_cmd("store-install", "sysx", root=True)
        self.assertEqual(rc, 1)
        self.assertIn("part of the system", recs[0][1])

    def test_store_update_and_remove_only_store_apps(self):
        for cmd in ("store-update", "store-remove"):
            rc, recs, _ = self.run_cmd(cmd, "manual", root=True)
            self.assertEqual(rc, 1, cmd)
            self.assertIn("not an application from the store", recs[0][1])
        self.assertEqual(self.logged("-S") + self.logged("-Rs"), [])

    def test_store_update_waits_or_goes(self):
        rc, recs, _ = self.run_cmd("store-update", "app", root=True)
        self.assertEqual((rc, [r[:2] for r in recs if r[0] == "blocked"]), (3, [["blocked", "libB"]]))
        rc, recs, err = self.run_cmd("store-update", "app2", root=True)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.read()["local"]["app2"]["version"], "2")

    def test_remove_keeps_a_dependency_the_system_needs(self):
        rc, recs, err = self.run_cmd("store-remove", "app", root=True)
        self.assertEqual(rc, 0, err)
        local = self.read()["local"]
        self.assertNotIn("app", local)
        self.assertIn("libB", local)     # sysx needs it
        self.assertIn("libA", local)     # app2 needs it

    def test_installed_tells_where_each_package_comes_from(self):
        rc, recs, err = self.run_cmd("installed", "app", "manual", "sysx", "libB", "missing")
        self.assertEqual(rc, 0, err)
        self.assertEqual(recs, [["installed", "app", "1", "store"], ["installed", "manual", "1", "user"],
                                ["installed", "sysx", "1", "system"], ["installed", "libB", "1", "system"]])

    def test_store_install_adopts_what_the_user_installed(self):
        rc, recs, err = self.run_cmd("store-install", "manual", root=True)
        self.assertEqual(rc, 0, err)
        self.assertEqual(recs, [["status", "installed"]])
        self.assertEqual(self.logged("-S"), [])
        with open(self.store) as f:
            self.assertIn("manual", f.read().split())
        rc, recs, _ = self.run_cmd("installed", "manual")
        self.assertEqual(recs, [["installed", "manual", "1", "store"]])
        # A package the installation put in stays the system's.
        rc, recs, _ = self.run_cmd("store-install", "sysx", root=True)
        self.assertEqual(rc, 1)
        self.assertIn("part of the system", recs[0][1])

    def test_store_sync_takes_over_applications_installed_by_hand(self):
        os.symlink("/usr/share/applications/removed.desktop", os.path.join(self.apps, "removed.desktop"))
        with open(os.path.join(self.apps, "mine.desktop"), "w") as f:
            f.write("[Desktop Entry]\n")
        rc, recs, err = self.run_cmd("store-sync", root=True)
        self.assertEqual((rc, recs), (0, []), err)
        with open(self.store) as f:
            # gone is not installed; tool has no launcher; sysx and libB are the system's.
            self.assertEqual(f.read().split(), ["app", "app2", "manual"])
        self.assertEqual(os.readlink(os.path.join(self.apps, "manual.desktop")), "/usr/share/applications/manual.desktop")
        # A link to a launcher no store application has goes; the user's own files stay.
        self.assertEqual(sorted(os.listdir(self.apps)), ["manual.desktop", "mine.desktop", "other.desktop"])
        rc, recs, _ = self.run_cmd("installed", "manual", "tool", "dot-extra")
        self.assertEqual(recs, [["installed", "manual", "1", "store"], ["installed", "tool", "1", "user"],
                                ["installed", "dot-extra", "1", "system"]])
        rc, recs, _ = self.run_cmd("store-install", "dot-extra", root=True)
        self.assertEqual(rc, 1)
        # Then the store removes it like any other.
        rc, _, err = self.run_cmd("store-remove", "manual", root=True)
        self.assertEqual(rc, 0, err)
        self.assertNotIn("manual.desktop", os.listdir(self.apps))

    def test_store_sync_waits_for_the_installation(self):
        os.remove(self.system)
        rc, _, err = self.run_cmd("store-sync", root=True)
        self.assertEqual(rc, 0, err)
        with open(self.store) as f:
            self.assertEqual(f.read().split(), ["app", "app2", "gone"])
        self.assertEqual(sorted(os.listdir(self.apps)), ["other.desktop"])

    def test_store_sync_drops_what_pacman_removed(self):
        self.run_cmd("store-sync", root=True)
        st = self.read()
        del st["local"]["manual"]
        self.write(st)
        rc, _, err = self.run_cmd("store-sync", root=True)
        self.assertEqual(rc, 0, err)
        with open(self.store) as f:
            self.assertEqual(f.read().split(), ["app", "app2"])
        self.assertEqual(sorted(os.listdir(self.apps)), ["other.desktop"])

    def test_owner_of_a_launcher(self):
        link = os.path.join(self.tmp, "manual.desktop")
        os.symlink("/usr/share/applications/manual.desktop", link)
        rc, recs, err = self.run_cmd("owner", "/usr/share/applications/manual.desktop")
        self.assertEqual((rc, recs), (0, [["installed", "manual", "1", "user"]]), err)
        rc, recs, _ = self.run_cmd("owner", "/usr/share/applications/nobody.desktop")
        self.assertEqual((rc, recs), (0, []))

    def test_bundle_install_options_come_before_the_names(self):
        rc, _, err = self.run_cmd("install", "newapp2", root=True)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.logged("-S")[0][-2:], ["--", "newapp2"])
        self.assertIn("--noconfirm", self.logged("-S")[0][:4])


if __name__ == "__main__":
    unittest.main()
