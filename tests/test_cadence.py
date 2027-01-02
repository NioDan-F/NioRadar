from unittest import TestCase
from cadence import due, slot, PERIOD, OFFSET
from pathlib import Path
import re


class ClockTests(TestCase):
    def test_workflow_times_and_deduplication(self):
        cron = re.findall("cron: '([^']+)'",Path('.github/workflows/news.yml').read_text())
        self.assertEqual(cron,['17 */2 * * *','17 1-23/2 * * *'])
        for skip_primary in [False, True]:
            starts = []
            for hour in range(7*24):
                if skip_primary and hour%2==0:
                    continue
                now = 17000 * 86400 + hour*3600 + OFFSET
                if due(now,starts[-1] if starts else 0):
                    starts.append(now)
            self.assertEqual(len(starts),84)
            self.assertTrue(all(b-a==PERIOD for a,b in zip(starts,starts[1:])))
        self.assertEqual([((i*2+7)%24) for i in range(12)], [7,9,11,13,15,17,19,21,23,1,3,5])

    def test_boundaries_and_delayed_runs(self):
        start = 18000*86400+OFFSET
        self.assertEqual(slot(start-1),start-PERIOD)
        self.assertTrue(due(start,start-1))
        self.assertFalse(due(start+7199,start+300))
        self.assertTrue(due(start+7200,start+300))
        self.assertTrue(due(start,start+100))
