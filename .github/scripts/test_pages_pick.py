"""Tests for pages_pick.sh. Run on Linux or in Git Bash, `bash` has to be on the path."""
import os
import re
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKFLOW = (HERE.parent / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
LAUNCH = re.search(r'LAUNCH: "([^"]+)"', WORKFLOW).group(1)
AT = int(datetime.fromisoformat(LAUNCH).timestamp())


def pick(now, event='push', what=''):
    env = dict(os.environ, LAUNCH=LAUNCH, NOW=str(now), EVENT=event, WHAT=what, SLEEP='echo slept')
    return subprocess.run(['bash', 'pages_pick.sh'], cwd=HERE, env=env, capture_output=True, text=True)


class Pick(unittest.TestCase):
    def test_launch_is_midnight_in_graz(self):
        self.assertEqual(datetime.fromtimestamp(AT, timezone.utc).isoformat(), '2026-12-23T23:00:00+00:00')

    def test_before_and_after(self):
        self.assertEqual(pick(AT - 1).stdout, 'teaser\n')
        self.assertEqual(pick(AT).stdout, 'site\n')
        self.assertEqual(pick(AT + 9999999).stdout, 'site\n')

    def test_schedule_waits(self):
        r = pick(AT - 1380, 'schedule')
        self.assertEqual(r.stdout, 'site\n')
        self.assertIn('slept 1380', r.stderr)

    def test_schedule_much_too_early(self):
        r = pick(AT - 3601, 'schedule')
        self.assertEqual(r.stdout, 'teaser\n')
        self.assertNotIn('slept', r.stderr)

    def test_button(self):
        self.assertEqual(pick(AT + 5, 'workflow_dispatch', 'teaser').stdout, 'teaser\n')
        self.assertEqual(pick(AT - 5, 'workflow_dispatch', 'site').stdout, 'site\n')
        self.assertEqual(pick(AT - 5, 'workflow_dispatch', 'auto').stdout, 'teaser\n')
        self.assertNotEqual(pick(AT, 'workflow_dispatch', 'typo').returncode, 0)

    def test_first_schedule_starts_within_the_hour_before(self):
        crons = re.findall(r'cron: "(\d+) (\d+) (\d+) (\d+) \*"', WORKFLOW)
        self.assertGreaterEqual(len(crons), 2)
        starts = [int(datetime(2026, int(mo), int(d), int(h), int(m), tzinfo=timezone.utc).timestamp()) - AT
                  for m, h, d, mo in crons]
        self.assertTrue(-3600 <= starts[0] < 0, starts)
        self.assertTrue(all(0 < s < 7 * 3600 for s in starts[1:]), starts)


if __name__ == '__main__':
    unittest.main()
