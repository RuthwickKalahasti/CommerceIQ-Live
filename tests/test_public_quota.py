"""No network calls; tests count provider attempts, not just user questions."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from src.ai.public_quota import reserve_attempt, QuotaExceeded

class PublicQuotaTest(unittest.TestCase):
    def test_minute_and_daily_caps(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"COMMERCEIQ_PUBLIC":"1"}):
            path=Path(root)/"quota.sqlite"
            now=1767225600
            for _ in range(4):
                reserve_attempt(path,now)
            with self.assertRaises(QuotaExceeded):
                reserve_attempt(path,now)
            for n in range(26):
                reserve_attempt(path,now+61*(n+1))
            with self.assertRaises(QuotaExceeded):
                reserve_attempt(path,now+61*28)
            reserve_attempt(path,now+86400)
    def test_contention(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"COMMERCEIQ_PUBLIC":"1"}):
            path=Path(root)/"quota.sqlite"
            def request(_):
                try:
                    reserve_attempt(path,1767225600)
                    return True
                except QuotaExceeded:
                    return False
            with ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(sum(pool.map(request,range(16))),4)
    def test_local_mode_not_capped(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"COMMERCEIQ_PUBLIC":"0"}):
            path=Path(root)/"quota.sqlite"
            for _ in range(50): reserve_attempt(path,1767225600)
            self.assertFalse(path.exists())

if __name__=="__main__":
    unittest.main()
