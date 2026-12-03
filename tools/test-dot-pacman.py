#!/usr/bin/env python3
"""Tests of the pacman wrapper of dot-immutable: which commands open the locked system.
Runs it under `unshare -r` (user id 0) with stand-ins for pacman and dot-readonly.

    python3 -I tools/test-dot-pacman.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WRAPPER = os.path.join(HERE, "..", "packages", "dot-immutable", "dot-pacman")

OPENS = ["-S foo", "-Syu", "-Su", "-S --needed -- foo", "-U f.pkg", "-R foo", "-Rs foo",
         "-R --recursive foo", "-Rc foo", "-Rns foo", "-Sy", "--sync foo", "--remove foo"]
READ_ONLY = ["-Ss foo", "-Si foo", "-Sl", "-Sg", "-Sc", "-Sp foo", "-S --print foo",
             "-Sup --print-format %n", "-Rp foo", "-Rsp foo", "-Up f.pkg", "-Qi foo", "-Q",
             "--sync --search foo", "--sync --info foo", "-Qs foo", "-Fl foo"]


class Wrapper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        ro = os.path.join(cls.tmp, "dot-readonly")
        with open(ro, "w") as f:
            f.write('#!/bin/bash\necho "$1"\n')
        os.chmod(ro, 0o755)
        with open(WRAPPER) as f:
            text = f.read()
        text = text.replace("/usr/bin/dot-readonly", ro).replace("real=/usr/bin/pacman", "real=/bin/true")
        cls.wrapper = os.path.join(cls.tmp, "pacman")
        with open(cls.wrapper, "w") as f:
            f.write(text)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def opens(self, args):
        env = {k: v for k, v in os.environ.items() if k != "FAKEROOTKEY"}
        out = subprocess.run(["unshare", "-r", "bash", self.wrapper, *args.split()],
                             capture_output=True, text=True, env=env, timeout=30).stdout
        return "hook-pre" in out

    def test_changes_open_the_system(self):
        for args in OPENS:
            self.assertTrue(self.opens(args), args)

    def test_questions_leave_it_locked(self):
        for args in READ_ONLY:
            self.assertFalse(self.opens(args), args)


if __name__ == "__main__":
    unittest.main()
