# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""The WebView2 profile of an elevated SoftTunes: only in folders administrators
control (REGLES: an elevated process never writes where the user can)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))

import webview_profile as wp  # noqa: E402


class ElevatedProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.sid = wp.current_user_sid()
        # These tests run without admin rights: the folders are owned by this user,
        # who must also be able to create the next one. The real run uses PARENT_SDDL.
        self.me = frozenset({self.sid})
        self.parent = wp.PARENT_SDDL + f"(A;OICI;FA;;;{self.sid})"

    def make(self, trusted: frozenset[str] | None = None) -> Path:
        return wp.elevated_profile_dir(self.base, self.sid, trusted or self.me, self.parent)

    def test_folders_and_rights(self) -> None:
        leaf = self.make()
        self.assertEqual(leaf, self.base / "Mr-Aurevo-X" / "SoftTunes" / "WebView2" / self.sid)
        for folder in (self.base / "Mr-Aurevo-X", self.base / "Mr-Aurevo-X" / "SoftTunes", leaf.parent):
            self.assertTrue(wp.dacl_sddl(folder).startswith("D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;0x1200a9;;;BU)"))
        dacl = wp.dacl_sddl(leaf)
        self.assertEqual(dacl, wp.LEAF_SDDL.format(sid=self.sid))
        self.assertNotIn(";;;BU)", dacl)  # other users: nothing
        self.assertEqual(self.make(), leaf)  # second run reuses it

    def test_production_rights_leave_users_read_only_on_the_way(self) -> None:
        self.assertEqual(wp.PARENT_SDDL, "D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;0x1200a9;;;BU)")
        self.assertEqual(wp.TRUSTED_OWNERS, frozenset({"S-1-5-18", "S-1-5-32-544"}))
        # leaf: no DELETE (0x10000), WRITE_DAC (0x40000), WRITE_OWNER (0x80000) for the user
        self.assertEqual(0x1201FF & 0xD0000, 0)

    def test_folder_owned_by_someone_else_is_refused(self) -> None:
        (self.base / "Mr-Aurevo-X").mkdir()  # owned by this user, not by administrators
        with self.assertRaises(wp.ProfileFolderError):
            wp.elevated_profile_dir(self.base, self.sid)

    def test_link_on_the_way_is_refused(self) -> None:
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        (self.base / "Mr-Aurevo-X").mkdir()
        link = self.base / "Mr-Aurevo-X" / "SoftTunes"
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(elsewhere)],
                              capture_output=True, check=False)
        if made.returncode != 0:
            self.skipTest("junction not available")
        self.addCleanup(link.rmdir)
        with self.assertRaises(wp.ProfileFolderError):
            self.make()
        self.assertEqual(list(elsewhere.iterdir()), [])  # nothing created through the link

    def test_bad_sid_is_refused(self) -> None:
        for sid in ("S-1-5-21-1-..\\x", "Everyone", "S-1-5-21-1)(A;;FA;;;WD"):
            with self.subTest(sid=sid), self.assertRaises(wp.ProfileFolderError):
                wp.elevated_profile_dir(self.base, sid, self.me, self.parent)

    def test_program_data_comes_from_the_windows_api(self) -> None:
        with unittest.mock.patch.dict("os.environ", {"ProgramData": str(self.base), "PROGRAMDATA": str(self.base)}):
            self.assertNotEqual(wp.program_data(), self.base)


class TakeOverTests(unittest.TestCase):
    """A folder the user created first under %ProgramData% (any program can) is taken
    over by the elevated SoftTunes instead of blocking it, without following links."""

    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.sid = wp.current_user_sid()
        self.sddl = wp.PARENT_SDDL + f"(A;OICI;FA;;;{self.sid})"

    def junction(self, link: Path, target: Path) -> None:
        if subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                          capture_output=True, check=False).returncode != 0:
            self.skipTest("junction not available")
        self.addCleanup(lambda: link.rmdir() if link.exists() else None)

    @staticmethod
    def rights(path: Path) -> str:
        """The ACEs of a DACL, without the inherited / protected marks."""
        return re.sub(r"ID(?=[;A-Z]*;)", "", wp.dacl_sddl(path)).replace("D:P", "D:")

    def test_takes_over_without_touching_what_it_holds(self) -> None:
        folder = self.base / "Mr-Aurevo-X"
        (folder / "child" / "grand").mkdir(parents=True)
        (folder / "file.txt").write_bytes(b"x")
        outside = self.base / "outside"
        (outside / "inner").mkdir(parents=True)
        self.junction(folder / "link", outside)
        inside = [folder / "child", folder / "file.txt"]
        untouched = [folder / "child" / "grand", outside, outside / "inner"]
        rights = {p: self.rights(p) for p in inside}
        exact = {p: wp.dacl_sddl(p) for p in untouched}
        self.assertFalse(wp.dacl_sddl(folder).startswith("D:P"))
        wp.take_over_dir(folder, self.sddl, self.sid, self.sid)
        self.assertEqual(wp.dacl_sddl(folder), self.sddl)
        self.assertEqual(wp.owner_sid(folder), self.sid)
        # Windows keeps the rights its entries had (made explicit): none added, none of the new ones.
        self.assertEqual({p: self.rights(p) for p in inside}, rights)
        self.assertEqual({p: wp.dacl_sddl(p) for p in untouched}, exact)  # deeper, and through the link

    def test_junction_is_refused(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        before = wp.dacl_sddl(outside)
        self.junction(self.base / "Mr-Aurevo-X", outside)
        with self.assertRaises(wp.ProfileFolderError):
            wp.take_over_dir(self.base / "Mr-Aurevo-X", self.sddl, self.sid, self.sid)
        self.assertEqual(wp.dacl_sddl(outside), before)

    def test_other_owner_is_refused(self) -> None:
        folder = self.base / "Mr-Aurevo-X"
        folder.mkdir()
        before = wp.dacl_sddl(folder)
        with self.assertRaises(wp.ProfileFolderError):
            wp.take_over_dir(folder, self.sddl, "S-1-5-21-1-2-3-1001", self.sid)
        self.assertEqual(wp.dacl_sddl(folder), before)

    def test_protected_dir_takes_over_only_for_the_user(self) -> None:
        folder = self.base / "x"
        folder.mkdir()
        (folder / "planted.json").write_bytes(b"x")
        with unittest.mock.patch.object(wp, "take_over_dir") as took, \
             unittest.mock.patch.object(wp, "owner_sid", side_effect=[self.sid, "S-1-5-32-544"]):
            wp._protected_dir(folder, self.sddl, wp.TRUSTED_OWNERS, self.sid, self.sid)
        took.assert_called_once_with(folder, self.sddl, self.sid, self.sid)
        # What a program of the user had put there is never used: kept aside, in a new folder.
        self.assertEqual(list(folder.iterdir()), [])
        self.assertEqual([p.read_bytes() for p in self.base.glob("x.old-*/planted.json")], [b"x"])
        with unittest.mock.patch.object(wp, "take_over_dir"), \
             unittest.mock.patch.object(wp, "owner_sid", return_value=self.sid), \
             self.assertRaises(wp.ProfileFolderError):
            wp._protected_dir(folder, self.sddl, wp.TRUSTED_OWNERS, self.sid, self.sid)  # still not admin-owned
        with self.assertRaises(wp.ProfileFolderError):
            wp._protected_dir(folder, self.sddl, wp.TRUSTED_OWNERS)  # no user given: refused

    def test_link_is_refused_before_any_take_over(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        self.junction(self.base / "Mr-Aurevo-X", outside)
        with unittest.mock.patch.object(wp, "take_over_dir") as took, self.assertRaises(wp.ProfileFolderError):
            wp._protected_dir(self.base / "Mr-Aurevo-X", self.sddl, wp.TRUSTED_OWNERS, self.sid)
        took.assert_not_called()

    def test_every_folder_of_the_chain_may_be_taken_over_for_this_user_only(self) -> None:
        with unittest.mock.patch.object(wp, "_protected_dir") as made:
            wp.elevated_profile_dir(self.base, self.sid)
        self.assertEqual(len(made.call_args_list), 4)
        for call in made.call_args_list:
            self.assertEqual(call.args[2:], (wp.TRUSTED_OWNERS, self.sid, "BA"))

    def test_user_created_chain_is_taken_over_end_to_end(self) -> None:
        # Folders created first by this (non-admin) user, as on the real PC. The test
        # cannot make administrators the owner, so the owner stays this user and counts
        # as trusted only for folders the app created or the real take_over_dir handled.
        pre = [self.base / "Mr-Aurevo-X", self.base / "Mr-Aurevo-X" / "SoftTunes"]
        pre[1].mkdir(parents=True)
        taken: list[Path] = []
        real = wp.take_over_dir

        def take(path: Path, sddl: str, user_sid: str, new_owner: str) -> None:
            real(path, sddl, user_sid, new_owner)
            taken.append(path)

        class TrustedOnceTaken:
            def __init__(self) -> None:
                self.path: Path | None = None

        owners = TrustedOnceTaken()
        real_owner = wp.owner_sid

        def owner(path: Path) -> str:
            owners.path = path
            return real_owner(path)

        class Trusted(frozenset):
            def __contains__(self, sid: object) -> bool:
                return bool(taken) or owners.path not in pre

        with unittest.mock.patch.object(wp, "take_over_dir", side_effect=take), \
             unittest.mock.patch.object(wp, "owner_sid", side_effect=owner):
            leaf = wp.elevated_profile_dir(self.base, self.sid, Trusted(), self.sddl, new_owner=self.sid)
        # The first one was taken over then set aside, with the second one inside it.
        self.assertEqual(taken, pre[:1])
        self.assertEqual(len(list(self.base.glob("Mr-Aurevo-X.old-*/SoftTunes"))), 1)
        for folder in pre:
            self.assertEqual(wp.dacl_sddl(folder), self.sddl)
        self.assertEqual(wp.dacl_sddl(leaf), wp.LEAF_SDDL.format(sid=self.sid))


if __name__ == "__main__":
    unittest.main()
