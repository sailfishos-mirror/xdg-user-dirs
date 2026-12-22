#!/usr/bin/env python3
#
# Test that on-demand directories (marked with a '?' in user-dirs.defaults)
# are registered in user-dirs.dirs, but not created.
#
# Usage: test-on-demand.py <xdg-user-dirs-update> <xdg-user-dir> <user-dirs.defaults>

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

UPDATE_EXE = None
LOOKUP_EXE = None
DEFAULTS_FILE = None


class OnDemandDirsTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix='xdg-user-dirs-test-')
        self.addCleanup(shutil.rmtree, self.tmpdir)

        self.home = os.path.join(self.tmpdir, 'home')
        self.config_home = os.path.join(self.home, '.config')
        self.user_dirs_file = os.path.join(self.config_home, 'user-dirs.dirs')
        os.makedirs(self.config_home)

        sysconf_dir = os.path.join(self.tmpdir, 'etc')
        os.mkdir(sysconf_dir)
        shutil.copy(DEFAULTS_FILE, os.path.join(sysconf_dir, 'user-dirs.defaults'))

        # Don't pick up anything from the system or the user running the tests
        self.env = {
            'HOME': self.home,
            'XDG_CONFIG_HOME': self.config_home,
            'XDG_CONFIG_DIRS': sysconf_dir,
            'LC_ALL': 'C',
            'PATH': os.environ.get('PATH', ''),
        }

    def run_update(self):
        subprocess.run([UPDATE_EXE], env=self.env, check=True)

    def lookup(self, name):
        res = subprocess.run(
            [LOOKUP_EXE, name], env=self.env, check=True, capture_output=True, text=True
        )
        return res.stdout.strip()

    def write_user_dirs(self, entries):
        """Write a user-dirs.dirs file, paths are relative to the homedir."""
        with open(self.user_dirs_file, 'w') as f:
            for name, path in entries.items():
                f.write('XDG_{}_DIR="$HOME/{}"\n'.format(name, path))

    def read_user_dirs(self):
        """Read user-dirs.dirs, returns a dict of name -> value as written in the file."""
        entries = {}
        with open(self.user_dirs_file) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                key, value = line.split('=', 1)
                self.assertTrue(key.startswith('XDG_') and key.endswith('_DIR'), line)
                entries[key[4:-4]] = value.strip('"')
        return entries

    def exists(self, path):
        return os.path.exists(os.path.join(self.home, path))

    def test_registered_but_not_created(self):
        self.run_update()

        self.assertTrue(self.exists('Library'))
        self.assertFalse(self.exists('Library/Games'))
        self.assertFalse(self.exists('Library/Books'))

        dirs = self.read_user_dirs()
        self.assertEqual(dirs['LIBRARY'], '$HOME/Library')
        self.assertEqual(dirs['GAMES'], '$HOME/Library/Games')
        self.assertEqual(dirs['BOOKS'], '$HOME/Library/Books')

        # the on-demand marker must not end up in the user's file
        with open(self.user_dirs_file) as f:
            self.assertNotIn('?', f.read())

    def test_kept_on_second_run(self):
        self.run_update()
        os.rmdir(os.path.join(self.home, 'Projects'))
        self.run_update()

        dirs = self.read_user_dirs()
        # on-demand directories stay registered, even though they don't exist...
        self.assertEqual(dirs['GAMES'], '$HOME/Library/Games')
        self.assertEqual(dirs['BOOKS'], '$HOME/Library/Books')
        self.assertFalse(self.exists('Library/Games'))
        # ...while a regular directory that was removed is assigned to the homedir
        self.assertEqual(dirs['PROJECTS'], '$HOME/')

    def test_lookup(self):
        self.run_update()
        self.assertEqual(self.lookup('GAMES'), os.path.join(self.home, 'Library/Games'))

    def test_library_moved(self):
        # The Library directory was moved by the user before the on-demand
        # directories got registered: they must end up below the new location.
        os.mkdir(os.path.join(self.home, 'Stuff'))
        self.write_user_dirs({'LIBRARY': 'Stuff'})
        self.run_update()

        dirs = self.read_user_dirs()
        self.assertEqual(dirs['LIBRARY'], '$HOME/Stuff')
        self.assertEqual(dirs['GAMES'], '$HOME/Stuff/Games')
        self.assertEqual(dirs['BOOKS'], '$HOME/Stuff/Books')
        self.assertFalse(self.exists('Library'))
        self.assertFalse(self.exists('Stuff/Games'))

    def test_library_disabled(self):
        # The Library directory was disabled by pointing it to the homedir:
        # we fall back to the default location.
        self.write_user_dirs({'LIBRARY': ''})
        self.run_update()

        dirs = self.read_user_dirs()
        self.assertEqual(dirs['GAMES'], '$HOME/Library/Games')
        self.assertFalse(self.exists('Library'))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print('Usage: {} <xdg-user-dirs-update> <xdg-user-dir> <user-dirs.defaults>'.format(sys.argv[0]))
        sys.exit(2)
    DEFAULTS_FILE = sys.argv.pop()
    LOOKUP_EXE = sys.argv.pop()
    UPDATE_EXE = sys.argv.pop()
    unittest.main()
